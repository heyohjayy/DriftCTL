"""Rejected scans must preserve input files, the audit history and the previous report."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from driftctl.cli import app


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("expected.json").write_bytes(b'{"values":{"root_module":{}}}')
    Path("live.json").write_bytes(b'{"Vpcs":[]}')
    Path("driftctl.toml").write_bytes(b"[scan]\n")
    Path("other.toml").write_bytes(b"[scan]\n")
    Path("report.md").write_bytes(b"previous report")
    Path("events.jsonl").write_bytes(b'{"event_type":"legacy"}\n')
    return tmp_path


def _files(directory):
    return {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def _invoke(report="report.md", audit="events.jsonl", extra=()):
    return CliRunner().invoke(app, [
        "scan", "--expected", "expected.json", "--live", "live.json",
        "--report", report, "--audit", audit, *extra,
    ])


@pytest.mark.parametrize("output", ["report", "audit"])
@pytest.mark.parametrize("protected", [
    "expected.json", "live.json", "driftctl.toml", "other.toml",
    "terraform.tfstate", "terraform.tfstate.backup", "work/terraform.tfstate.d/test/terraform.tfstate",
    ".terraform/terraform.tfstate", "main.tf", "config.tfvars",
])
def test_cannot_write_over_inputs_or_state(project, output, protected):
    path = Path(protected)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'{"values":{}}\n')
    before = _files(project)
    result = _invoke(**{output: protected}, extra=("--config", "other.toml"))
    assert result.exit_code == 1 and "Scan failed" in result.output
    assert _files(project) == before


def test_distinct_paths_to_same_file_are_rejected(project):
    Path("alias").hardlink_to("expected.json")
    before = _files(project)
    result = _invoke(report="alias")
    assert result.exit_code == 1
    assert _files(project) == before


@pytest.mark.parametrize("shared", ["events.jsonl", "alias", "new.jsonl"])
def test_report_cannot_replace_audit_history(project, shared):
    if shared == "alias":
        Path(shared).hardlink_to("events.jsonl")
    before = _files(project)
    result = _invoke(report=shared, audit="new.jsonl" if shared == "new.jsonl" else "events.jsonl")
    assert result.exit_code == 1
    assert _files(project) == before


def test_invalid_audit_preserves_report_and_removes_temporary_file(project):
    Path("events.jsonl").write_bytes(b"invalid log\n")
    before = _files(project)
    result = _invoke()
    assert result.exit_code == 1 and "invalid JSON" in result.output
    assert _files(project) == before


def test_audit_write_failure_preserves_report(project, monkeypatch):
    def disk_full(*args):
        raise OSError("disk full")

    monkeypatch.setattr("driftctl.cli.write_audit_log", disk_full)
    before = _files(project)
    result = _invoke()
    assert result.exit_code == 1 and "disk full" in result.output
    assert _files(project) == before


def test_successful_report_replaces_file_without_truncating_other_links(project):
    Path("previous.md").hardlink_to("report.md")
    result = _invoke()
    assert result.exit_code == 0, result.output
    assert Path("previous.md").read_bytes() == b"previous report"
    assert "No drift detected" in Path("report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("relative", ["terraform.tfstate", "terraform.tfstate.d/dev/terraform.tfstate", ".terraform/terraform.tfstate", "main.tf"])
def test_alias_to_project_files_is_rejected_before_terraform_runs(project, monkeypatch, relative):
    inputs = project / "infra"
    original = inputs / relative
    original.parent.mkdir(parents=True)
    original.write_bytes(b"original")
    Path("alias.md").hardlink_to(original)
    before = _files(project)

    def unexpected(*args):
        pytest.fail("Terraform ran before checking paths")

    monkeypatch.setattr("driftctl.cli.load_terraform_state", unexpected)
    result = CliRunner().invoke(app, [
        "scan", "--terraform-dir", str(inputs), "--live", "live.json",
        "--report", "alias.md", "--audit", "events.jsonl",
    ])
    assert result.exit_code == 1 and "Scan failed" in result.output
    assert _files(project) == before
