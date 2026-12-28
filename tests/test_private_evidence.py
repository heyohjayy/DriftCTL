"""Exercise all three evidence outputs with synthetic values only."""

import json
from io import StringIO

import pytest
from rich.console import Console

from driftctl.audit import verify_audit_log, write_audit_log
from driftctl.detector import detect_drift
from driftctl.models import ResourceCategory, ResourceIdentity, ResourceSnapshot, ScanResult
from driftctl.reporting import render_markdown, render_terminal
from driftctl.severity_rules import classify_finding, default_rules


def _outputs(tmp_path, kind, before, after):
    def snapshots(attrs):
        if attrs is None:
            return []
        return [ResourceSnapshot(ResourceIdentity("aws", kind, "sample"), ResourceCategory.COMPUTE, attrs)]

    expected, live = snapshots(before), snapshots(after)
    finding, = detect_drift(expected, live)
    classify_finding(finding, default_rules())
    result = ScanResult("test", "2026-01-01", len(expected), len(live), (finding,))
    stream = StringIO()
    render_terminal(result, Console(file=stream, force_terminal=False, width=250))
    report = render_markdown(result)
    audit = tmp_path / "events.jsonl"
    write_audit_log(audit, result)
    verify_audit_log(audit)
    return stream.getvalue(), report, audit.read_text(encoding="utf-8")


def test_only_changed_lambda_variable_names_and_actions_are_written(tmp_path):
    before = {"environment": {"TOKEN": "dummy-old", "REMOVED": "dummy-out", "SAME": "dummy-stable"}}
    after = {"environment": {"TOKEN": "dummy-new", "ADDED": "dummy-in", "SAME": "dummy-stable"}}
    for output in _outputs(tmp_path, "lambda_function", before, after):
        assert "dummy-" not in output and "SAME" not in output
        for word in ("TOKEN", "REMOVED", "ADDED", "changed", "added", "removed"):
            assert word in output
    assert before["environment"]["TOKEN"] == "dummy-old"
    assert after["environment"]["TOKEN"] == "dummy-new"


def test_even_unchanged_environment_values_stay_out_of_audit_log(tmp_path):
    values = {"environment": {"API_KEY": "dummy-unchanged"}, "memory_size": 128}
    for output in _outputs(tmp_path, "lambda_function", values, {**values, "memory_size": 512}):
        assert "dummy-unchanged" not in output and "API_KEY" not in output
        assert "memory_size" in output and "512" in output


def _containers(value):
    return {"container_definitions": [{
        "name": "app", "environment": [{"name": "ACCESS", "value": value}],
        "secrets": [{"name": "DATABASE", "valueFrom": value}],
        "command": ["run", value], "entryPoint": [value], "healthCheck": {"command": [value]},
        "logConfiguration": {"options": {"header": value},
                             "secretOptions": [{"name": "LOG_KEY", "valueFrom": value}]},
        "firelensConfiguration": {"options": {"token": value}},
    }]}


def _events(value):
    return {"targets": [{"id": "app", "input": json.dumps({"value": value}),
                         "input_transformer": {"input_template": value}}]}


@pytest.mark.parametrize("kind,make,field", [
    ("ecs_task_definition", _containers, "ACCESS"),
    ("eventbridge_scheduled_rule", _events, "input"),
    ("lambda_function", lambda x: {"environment": {"ACCESS": x}}, "ACCESS"),
])
@pytest.mark.parametrize("side", ["modified", "unmanaged", "missing"])
def test_nested_values_stay_private_for_every_drift_type(tmp_path, kind, make, field, side):
    before = make("dummy-before") if side != "unmanaged" else None
    after = make("dummy-after") if side != "missing" else None
    for output in _outputs(tmp_path, kind, before, after):
        assert "dummy-" not in output
        assert field in output
        if kind != "lambda_function":
            assert "app" in output
        if kind == "ecs_task_definition":
            assert "DATABASE" in output and "LOG_KEY" in output


@pytest.mark.parametrize("make", [_events, _containers])
def test_unchanged_nested_settings_stay_private(tmp_path, make):
    before = make("dummy-same")
    after = {**before, "tags": {"owner": "team"}}
    for output in _outputs(tmp_path, "sample", before, after):
        assert "dummy-" not in output and "ACCESS" not in output
        assert "owner" in output and "team" in output


def test_offline_scan_compares_private_values_without_publishing_them(tmp_path, monkeypatch):
    from typer.testing import CliRunner
    from driftctl.cli import app

    monkeypatch.chdir(tmp_path)
    state = {"values": {"root_module": {"resources": [{
        "type": "aws_lambda_function", "mode": "managed", "name": "job",
        "values": {"function_name": "job", "environment": [{"variables": {"TOKEN": "dummy-old"}}]},
    }]}}}
    live = {"LambdaFunctions": [{"FunctionName": "job", "Environment": {"Variables": {"TOKEN": "dummy-new"}}}]}
    (tmp_path / "expected.json").write_text(json.dumps(state), encoding="utf-8")
    (tmp_path / "live.json").write_text(json.dumps(live), encoding="utf-8")
    run = CliRunner().invoke(app, [
        "scan", "--expected", "expected.json", "--live", "live.json",
        "--report", "report.md", "--audit", "log.jsonl",
    ])
    assert run.exit_code == 2, run.output
    log = tmp_path / "log.jsonl"
    verify_audit_log(log)
    for output in (run.output, (tmp_path / "report.md").read_text(encoding="utf-8"), log.read_text(encoding="utf-8")):
        assert "dummy-" not in output
        assert "TOKEN" in output and "changed" in output
