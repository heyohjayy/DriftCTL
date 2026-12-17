import shutil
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


@pytest.mark.parametrize(("scenario", "code", "expected", "alert"), [
    ("clean", 0, [], False),
    ("ordinary", 2, [Severity.MINOR], False),
    ("critical", 2, [Severity.CRITICAL], True),
])
def test_offline_reports(tmp_path, scenario, code, expected, alert):
    source = tmp_path / "evidence"
    assert scan(source, monitor.FIXTURES / f"{scenario}.json") == code
    archive = shutil.make_archive(str(tmp_path / "artifact"), "zip", source)
    downloaded = tmp_path / "downloaded"
    shutil.unpack_archive(archive, downloaded)
    severities = monitor.read_evidence(downloaded, code)
    assert severities == expected
    assert bool(monitor.alert_preview(severities)) == alert
    report = (downloaded / "report.md").read_text(encoding="utf-8")
    assert (f"### {expected[0].title()}" if expected else "No drift detected.") in report


def test_alert_only_for_critical_findings():
    lower = [Severity.MINOR, Severity.MODERATE, Severity.SEVERE]
    assert monitor.alert_preview(lower) is None
    preview = monitor.alert_preview([*lower, Severity.CRITICAL, Severity.CRITICAL])
    assert "Critical findings: 2" in preview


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
