"""Exercise the installed DriftCTL command using only synthetic inventories."""

import json
import os
import subprocess
import sys
from pathlib import Path

from driftctl.audit import verify_audit_log
from driftctl.models import Severity


FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "monitor"
EXPECTED = {
    "clean": [],
    "ordinary": [Severity.MINOR],
    "critical": [Severity.CRITICAL],
}


def read_evidence(directory: Path, exit_code: int) -> list[Severity]:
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

    severities = [
        Severity(event["finding"]["severity"])
        for event in events if event["event_type"] == "finding"
    ]
    if scan["finding_count"] != len(severities) or exit_code != (2 if severities else 0):
        raise ValueError("Scan exit code or finding count disagrees with audit events")
    if len(events) != 1 + scan["diagnostic_count"] + 3 * len(severities):
        raise ValueError("Incomplete audit log")
    if scan["expected_count"] != 1 or scan["live_count"] != 1:
        raise ValueError("Each test inventory must contain one security group")
    report = (directory / "report.md").read_text(encoding="utf-8")
    if scan["scan_id"] not in report:
        raise ValueError("Report and audit scan IDs differ")
    if not report.rstrip().endswith("DriftCTL reports drift only. It does not modify AWS or run Terraform."):
        raise ValueError("Incomplete scan report")
    return severities


def alert_preview(severities: list[Severity]) -> str | None:
    critical = severities.count(Severity.CRITICAL)
    if critical:
        return f"DriftCTL offline test. Critical findings: {critical}. Review the scan report."
    return None


def run(output: Path) -> None:
    # Only upload files from this run.
    output.mkdir(parents=True, exist_ok=False)
    for scenario, expected in EXPECTED.items():
        directory = output / scenario
        directory.mkdir()
        result = subprocess.run([
            "driftctl", "scan",
            "--expected", str(FIXTURES / "expected.json"),
            "--live", str(FIXTURES / f"{scenario}.json"),
            "--report", str(directory / "report.md"),
            "--audit", str(directory / "events.jsonl"),
        ], check=False)
        severities = read_evidence(directory, result.returncode)
        if severities != expected:
            raise ValueError(f"{scenario} expected {expected}, got {severities}")
        preview = alert_preview(severities)
        status = f"Drift detected: {severities[0]}" if severities else "Clean"
        summary = f"### Offline scan: {scenario}\n\n{status} (exit {result.returncode}).\n\n"
        summary += f"Slack preview: {preview}\n\n" if preview else "No alert.\n\n"
        print(summary)
        if "GITHUB_STEP_SUMMARY" in os.environ:
            with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
                stream.write(summary)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
