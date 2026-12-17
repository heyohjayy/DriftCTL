"""Exercise the installed DriftCTL command using only synthetic inventories."""

import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from driftctl.audit import verify_audit_log
from driftctl.models import Severity
from driftctl.presentation import readable_resource_type


FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "monitor"
EXPECTED = {
    # Number of live groups and expected finding severities.
    "clean": (1, []),
    "ordinary": (1, [Severity.MINOR]),
    "moderate": (1, [Severity.MODERATE]),
    "severe": (0, [Severity.SEVERE]),
    "critical": (1, [Severity.CRITICAL]),
    "mixed": (3, [Severity.MINOR, Severity.MODERATE, Severity.CRITICAL]),
}

URGENCY = {
    Severity.MINOR: "🔵 Informational",
    Severity.MODERATE: "🟡 Review required",
    Severity.SEVERE: "🟠 Urgent review",
    Severity.CRITICAL: "🚨🚨 🔴 IMMEDIATE ATTENTION REQUIRED",
}


def read_evidence(directory: Path, exit_code: int, live_count: int = 1) -> list[dict]:
    """Accept exit 2 only when a matching report and audit confirm findings."""
    if exit_code not in (0, 2):
        raise RuntimeError(f"DriftCTL scan failed with exit code {exit_code}")

    audit = directory / "events.jsonl"
    verify_audit_log(audit)
    events = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    if not events or events[0]["event_type"] != "scan":
        raise ValueError("Missing scan event")
    scan = events[0]
    if any(
        event.get("audit_schema") != "driftctl.audit.v1" or event["scan_id"] != scan["scan_id"]
        for event in events
    ):
        raise ValueError("Expected a single hash-chained scan")

    findings = [event["finding"] for event in events if event["event_type"] == "finding"]
    if scan["finding_count"] != len(findings) or exit_code != (2 if findings else 0):
        raise ValueError("Scan exit code or finding count disagrees with audit events")
    if len(events) != 1 + scan["diagnostic_count"] + 3 * len(findings):
        raise ValueError("Incomplete audit log")
    if scan["expected_count"] != 1 or scan["live_count"] != live_count:
        raise ValueError("Unexpected test inventory size")
    report = (directory / "report.md").read_text(encoding="utf-8")
    if scan["scan_id"] not in report:
        raise ValueError("Report and audit scan IDs differ")
    if not report.rstrip().endswith("DriftCTL reports drift only. It does not modify AWS or run Terraform."):
        raise ValueError("Incomplete scan report")
    return findings


def describe_group(snapshot: dict | None) -> str:
    if snapshot is None:
        return "Group absent"
    attributes = snapshot["attributes"]
    details = [f"{key}={value}" for key, value in attributes["tags"].items()]
    for rule in attributes["ingress"]:
        port = str(rule["from_port"])
        if rule["from_port"] != rule["to_port"]:
            port += f"-{rule['to_port']}"
        source = ", ".join(rule["cidr_blocks"])
        details.append(f"{port}/{rule['protocol'].upper()} from {source}")
    if not attributes["ingress"]:
        details.append("No inbound rules")
    return ", ".join(details)


def describe_change(finding: dict) -> str:
    if finding["live"]:
        for rule in finding["live"]["attributes"]["ingress"]:
            if (
                rule["protocol"] == "tcp"
                and rule["from_port"] == rule["to_port"] == 22
                and "0.0.0.0/0" in rule["cidr_blocks"]
            ):
                return "The security group allows SSH from any IPv4 address."
    if "ingress" in finding["changes"]:
        return "The inbound rules differ from Terraform state."
    return finding["severity_reason"].partition(": ")[-1]


def alert_preview(findings: list[dict], *, notify_clean: bool = False) -> str | None:
    if not findings:
        return "DriftCTL | Clean scan. No drift detected." if notify_clean else None

    # Keep report IDs when arranging findings from critical to minor.
    priority = (Severity.CRITICAL, Severity.SEVERE, Severity.MODERATE, Severity.MINOR)
    ranked = sorted(enumerate(findings, 1), key=lambda item: priority.index(Severity(item[1]["severity"])))
    highest = Severity(ranked[0][1]["severity"])
    lines = [f"DriftCTL | {highest.upper()} DRIFT DETECTED", URGENCY[highest], "Environment: Offline validation"]
    for index, finding in ranked:
        identity = finding["identity"]
        resource = readable_resource_type(identity["resource_type"])
        lines.extend([
            "",
            f"DRIFT-{index:04d} | {finding['severity'].upper()} | {resource} | {identity['name']}",
            f"Change: {describe_change(finding)}",
            f"Expected: {describe_group(finding['expected'])}",
            f"Current: {describe_group(finding['live'])}",
            f"Recommended action: {finding['remediation']['summary']}",
        ])
    lines.append("Remediation requires approval.")
    return "\n".join(lines)


def write_summary(scenario: str, status: str, preview: str | None) -> None:
    summary = f"### Offline scan: {scenario}\n\n{status}\n\n"
    summary += f"Slack preview (offline test)\n\n```text\n{preview}\n```\n\n" if preview else "No alert.\n\n"
    print(summary)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write(summary)


def run(output: Path, *, notify_clean: bool = False) -> None:
    # Only upload files from this run.
    output.mkdir(parents=True, exist_ok=False)
    for scenario, (live_count, expected) in EXPECTED.items():
        directory = output / scenario
        directory.mkdir()
        try:
            result = subprocess.run([
                "driftctl", "scan",
                "--expected", str(FIXTURES / "expected.json"),
                "--live", str(FIXTURES / f"{scenario}.json"),
                "--report", str(directory / "report.md"),
                "--audit", str(directory / "events.jsonl"),
            ], check=False)
            findings = read_evidence(directory, result.returncode, live_count)
            severities = [Severity(finding["severity"]) for finding in findings]
            if Counter(severities) != Counter(expected):
                raise ValueError(f"{scenario} expected {expected}, got {severities}")
            preview = alert_preview(findings, notify_clean=notify_clean)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            write_summary(scenario, "Scan or evidence check failed.",
                          "⚠️ DriftCTL | SCAN FAILED. Investigation required. Review the workflow logs.")
            raise
        status = "Drift detected" if findings else "Clean"
        write_summary(scenario, f"{status} (exit {result.returncode}).", preview)


if __name__ == "__main__":
    run(Path(sys.argv[1]), notify_clean=os.getenv("NOTIFY_CLEAN") == "true")
