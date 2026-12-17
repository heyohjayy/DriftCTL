import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

import offline_monitor as monitor
from driftctl.audit import AuditIntegrityError
from driftctl.cli import app
from driftctl.models import Severity


def scan(directory: Path, live: Path) -> int:
    result = CliRunner().invoke(app, [
        "scan", "--expected", str(monitor.FIXTURES / "expected.json"),
        "--live", str(live),
        "--report", str(directory / "report.md"),
        "--audit", str(directory / "events.jsonl"),
    ])
    return result.exit_code


@pytest.mark.parametrize(("scenario", "code", "urgency"), [
    ("clean", 0, None),
    ("ordinary", 2, "🔵 Informational"),
    ("moderate", 2, "🟡 Review required"),
    ("severe", 2, "🟠 Urgent review"),
    ("critical", 2, "🚨🚨 🔴 IMMEDIATE ATTENTION REQUIRED"),
    ("mixed", 2, "🚨🚨 🔴 IMMEDIATE ATTENTION REQUIRED"),
])
def test_offline_reports(tmp_path, scenario, code, urgency):
    source = tmp_path / "evidence"
    assert scan(source, monitor.FIXTURES / f"{scenario}.json") == code
    archive = shutil.make_archive(str(tmp_path / "artifact"), "zip", source)
    downloaded = tmp_path / "downloaded"
    shutil.unpack_archive(archive, downloaded)
    live_count, expected = monitor.EXPECTED[scenario]
    findings = monitor.read_evidence(downloaded, code, live_count)
    assert sorted(f["severity"] for f in findings) == sorted(expected)
    preview = monitor.alert_preview(findings)
    report = (downloaded / "report.md").read_text(encoding="utf-8")
    if not urgency:
        assert preview is None
        assert "No drift detected." in report
        assert "No drift detected." in monitor.alert_preview(findings, notify_clean=True)
        return
    assert urgency in preview
    assert preview.count("DRIFT DETECTED") == 1
    assert preview.count("Recommended action:") == len(expected)
    for index, finding in enumerate(findings, 1):
        assert f"### {finding['severity'].title()}" in report
        assert f"DRIFT-{index:04d}: {finding['identity']['name']}" in report
        assert f"DRIFT-{index:04d} | {finding['severity'].upper()}" in preview
        assert finding["remediation"]["summary"] in preview
    if Severity.CRITICAL in expected:
        assert preview.startswith("DriftCTL | CRITICAL DRIFT DETECTED")
        assert "SSH from any IPv4 address" in preview
        assert "22/TCP from 0.0.0.0/0" in preview
    if Severity.MINOR in expected:
        assert "Expected: Owner=platform" in preview
        assert "Current: Owner=operations" in preview
    if scenario == "mixed":
        assert preview.index("public-ssh") < preview.index("extra-group") < preview.index("monitor")


def test_every_severity_has_a_standalone_scan():
    assert {levels[0] for _, levels in monitor.EXPECTED.values() if len(levels) == 1} == set(Severity)


def test_failure_preview_keeps_the_job_failed(tmp_path, monkeypatch):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(subprocess, "run", lambda args, check: subprocess.CompletedProcess(args, 1))
    with pytest.raises(RuntimeError, match="exit code 1"):
        monitor.run(tmp_path / "evidence", notify_clean=True)
    message = summary.read_text(encoding="utf-8")
    assert "⚠️ DriftCTL | SCAN FAILED. Investigation required." in message
    assert "DRIFT DETECTED" not in message
    assert "No drift detected" not in message


def test_invalid_inventory_fails_scan(tmp_path):
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{", encoding="utf-8")
    code = scan(tmp_path, invalid)
    assert code == 1
    with pytest.raises(RuntimeError, match="exit code 1"):
        monitor.read_evidence(tmp_path, code)


def test_usage_error_with_exit_two_is_not_drift(tmp_path):
    code = scan(tmp_path, tmp_path / "missing.json")
    assert code == 2
    with pytest.raises(FileNotFoundError):
        monitor.read_evidence(tmp_path, code)


def test_reject_inconsistent_evidence(tmp_path):
    assert scan(tmp_path, monitor.FIXTURES / "critical.json") == 2
    with pytest.raises(ValueError, match="exit code"):
        monitor.read_evidence(tmp_path, 0)
    audit = tmp_path / "events.jsonl"
    original = audit.read_text(encoding="utf-8")
    audit.write_text(original.replace("critical", "minor"), encoding="utf-8")
    with pytest.raises(AuditIntegrityError):
        monitor.read_evidence(tmp_path, 2)
    audit.write_text("\n".join(original.splitlines()[:-1]), encoding="utf-8")
    with pytest.raises(ValueError, match="Incomplete audit"):
        monitor.read_evidence(tmp_path, 2)
    audit.write_text(original, encoding="utf-8")
    (tmp_path / "report.md").write_text("Wrong scan", encoding="utf-8")
    with pytest.raises(ValueError, match="scan IDs differ"):
        monitor.read_evidence(tmp_path, 2)
