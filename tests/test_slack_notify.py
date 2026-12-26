"""Exercise the offline monitor and both Slack delivery paths without making network calls."""

import http.client
import json
import os
import re
import subprocess
from unittest.mock import Mock

import pytest
import yaml
from typer.testing import CliRunner

import offline_monitor as monitor
import slack_notify as slack
from driftctl.cli import app


FAKE_HOOK = "https://hooks.slack.com/services/test/workspace/unused-secret"
RUN = "https://github.com/example/drift/actions/runs/123"
WORKFLOWS = monitor.FIXTURES.parents[2] / ".github/workflows"


@pytest.fixture(autouse=True)
def connection(monkeypatch):
    factory = Mock()
    monkeypatch.setattr(http.client, "HTTPSConnection", factory)
    response = factory.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = b"ok\n"
    return factory


@pytest.fixture
def delivery(monkeypatch):
    settings = {
        "GITHUB_REPOSITORY": "example/drift",
        "GITHUB_RUN_ID": "123",
        "ARTIFACT_ID": "456",
        "SLACK_WEBHOOK_URL": FAKE_HOOK,
        "MONITOR_RESULT": "success",
        "SCAN_OUTCOME": "success",
        "PREVIEW_JSON": json.dumps("DriftCTL | Test\nOffline validation"),
    }
    for key, value in settings.items():
        monkeypatch.setenv(key, value)


@pytest.fixture
def output(monkeypatch, tmp_path):
    # Exercise the CLI and isolate the test from the runner's real output files.
    def invoke(args, check):
        result = CliRunner().invoke(app, args[1:])
        return subprocess.CompletedProcess(args, result.exit_code)

    monkeypatch.setattr(subprocess, "run", invoke)
    path = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(path))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    return path


@pytest.mark.parametrize(("scenario", "heading"), [
    ("clean", "🟢 DriftCTL | Clean scan"),
    ("minor", "MINOR DRIFT DETECTED"),
    ("moderate", "MODERATE DRIFT DETECTED"),
    ("severe", "SEVERE DRIFT DETECTED"),
    ("critical", "CRITICAL DRIFT DETECTED"),
    ("mixed", "CRITICAL DRIFT DETECTED"),
])
def test_single_delivery(tmp_path, output, delivery, connection, monkeypatch, scenario, heading):
    evidence = tmp_path / "evidence"
    monitor.run(evidence, scenario=scenario, notify_clean=scenario == "clean")
    assert len(list(evidence.glob("*/report.md"))) == 1
    assert len(list(evidence.glob("*/events.jsonl"))) == 1
    line, = output.read_text(encoding="utf-8").splitlines()
    key, preview = line.split("=", 1)
    assert key == "preview"
    monkeypatch.setenv("PREVIEW_JSON", preview)
    assert slack.main() == 0
    connection.assert_called_once_with("hooks.slack.com", timeout=10)
    client = connection.return_value
    client.request.assert_called_once()
    method, path, body, headers = client.request.call_args.args
    assert method == "POST" and path == "/services/test/workspace/unused-secret"
    assert headers["Content-Type"].startswith("application/json")
    client.close.assert_called_once()
    payload = json.loads(body)
    assert heading in payload["text"]
    title, *sections, links = [block["text"] for block in payload["blocks"]]
    assert title["text"].startswith("Test | ")
    assert all(section["type"] == "plain_text" for section in sections)
    assert "Offline validation" in sections[0]["text"]
    assert f"<{RUN}/artifacts/456|" in links["text"]
    assert f"<{RUN}|" in links["text"]
    if scenario == "mixed":
        message = "\n".join(section["text"] for section in sections)
        assert len([s for s in sections if s["text"].startswith("DRIFT-")]) == 3
        assert message.index("public-ssh") < message.index("extra-group") < message.index("monitor")
        assert message.count("Recommended action:") == 3
    if scenario == "clean":
        assert "Expected: 1 | Live: 1 | Findings: 0" in sections[0]["text"]


@pytest.mark.parametrize("scenario", ["", "clean"])
def test_preview_only_or_silent_clean(tmp_path, output, scenario, connection):
    monitor.run(tmp_path / "evidence", scenario=scenario)
    assert not output.exists()
    assert (tmp_path / "evidence/clean/events.jsonl").is_file()
    connection.assert_not_called()


def test_reject_unknown_sample(tmp_path, output):
    with pytest.raises(ValueError, match="Unknown"):
        monitor.run(tmp_path / "evidence", scenario="../private")
    assert not output.exists()


def test_inventory_text_cannot_create_slack_mentions(delivery, connection, monkeypatch):
    text = "Owner=<!channel> <https://example.com|untrusted link>"
    monkeypatch.setenv("PREVIEW_JSON", json.dumps("DriftCTL | MINOR DRIFT DETECTED\n" + text))
    assert slack.main() == 0
    payload = json.loads(connection.return_value.request.call_args.args[2])
    assert payload["blocks"][1]["text"] == {"type": "plain_text", "text": text}
    assert text not in payload["text"]
    assert text not in payload["blocks"][-1]["text"]["text"]


def test_failed_scan_never_links_to_evidence(tmp_path, output, delivery, connection, monkeypatch):
    with pytest.raises(RuntimeError, match="exit code 1"):
        monitor.run(tmp_path / "evidence", scenario="failure")
    assert not output.exists()
    monkeypatch.setenv("MONITOR_RESULT", "failure")
    monkeypatch.setenv("SCAN_OUTCOME", "failure")
    monkeypatch.setenv("SCENARIO", "failure")
    assert slack.main() == 0
    payload = json.loads(connection.return_value.request.call_args.args[2])
    assert "SCAN FAILED" in payload["text"]
    assert "Intentional test" in str(payload)
    assert RUN in str(payload) and "/artifacts/" not in str(payload)


@pytest.mark.parametrize(("outcome", "evidence"), [
    ("skipped", "skipped"), ("success", "skipped"), ("success", "failure"), ("", ""),
])
def test_failed_workflow_does_not_report_drift(delivery, connection, monkeypatch, outcome, evidence):
    monkeypatch.setenv("MONITOR_RESULT", "failure")
    monkeypatch.setenv("SCAN_OUTCOME", outcome)
    monkeypatch.setenv("EVIDENCE_OUTCOME", evidence)
    assert slack.main() == 0
    payload = json.loads(connection.return_value.request.call_args.args[2])
    assert "WORKFLOW FAILED" in payload["text"]
    assert "/artifacts/" not in str(payload)
    if outcome == "success":
        assert "The scan completed" in str(payload)
        assert "report and audit log" in str(payload)
    else:
        assert "The scan completed" not in str(payload)


@pytest.mark.parametrize(("key", "value"), [
    ("SLACK_WEBHOOK_URL", ""),
    ("SLACK_WEBHOOK_URL", FAKE_HOOK.replace("slack.com", "slack.com.example.org")),
    ("SLACK_WEBHOOK_URL", FAKE_HOOK.replace("https:", "http:")),
    ("SLACK_WEBHOOK_URL", FAKE_HOOK + "?redirect=example.org"),
    ("PREVIEW_JSON", ""),
    ("PREVIEW_JSON", json.dumps("Title\n" + "x" * 3001)),
    ("MONITOR_RESULT", "cancelled"),
    ("ARTIFACT_ID", ""),
    ("SCAN_OUTCOME", "failure"),
])
def test_invalid_input_stops_before_network(delivery, connection, monkeypatch, capsys, key, value):
    monkeypatch.setenv(key, value)
    assert slack.main() == 1
    connection.assert_not_called()
    error = capsys.readouterr().err
    assert error and "unused-secret" not in error


@pytest.mark.parametrize("status", [200, 302, 400, 403, 429, 500])
def test_rejected_delivery_does_not_leak_body_or_retry(delivery, connection, capsys, status):
    client = connection.return_value
    client.getresponse.return_value.status = status
    client.getresponse.return_value.read.return_value = FAKE_HOOK.encode()
    assert slack.main() == 1
    client.request.assert_called_once()
    client.close.assert_called_once()
    captured = capsys.readouterr()
    assert f"HTTP {status}" in captured.err
    assert "unused-secret" not in captured.err + captured.out


@pytest.mark.parametrize("error", [TimeoutError, http.client.HTTPException])
def test_network_failure_is_redacted(delivery, connection, capsys, error):
    client = connection.return_value
    client.request.side_effect = error(FAKE_HOOK)
    assert slack.main() == 1
    client.request.assert_called_once()
    client.close.assert_called_once()
    captured = capsys.readouterr()
    assert "unconfirmed" in captured.err
    assert "unused-secret" not in captured.err + captured.out


def test_workflow_keeps_secret_out_of_scan_job_and_pull_requests():
    workflow = WORKFLOWS / "drift-monitor.yml"
    source = workflow.read_text(encoding="utf-8")
    scan, notify = source.split("\n  notify:\n")
    assert "slack-notifications" not in scan
    assert "secrets." not in scan
    assert "pull_request_target" not in source
    assert "github.event_name == 'workflow_dispatch' && inputs.send_slack" in notify
    assert "inputs.scenario != 'clean' || inputs.notify_clean" in notify
    assert "needs.monitor.result == 'failure'" in notify
    assert "environment: slack-notifications" in notify
    assert "github.ref == 'refs/heads/main' &&" in notify
    assert notify.count("github.ref") == 1
    assert "SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK_URL }}" in notify


@pytest.fixture
def lab_delivery(delivery, monkeypatch):
    for key, value in {
        "NOTIFICATION_SOURCE": "aws-lab", "LAB_RESULT": "clean",
        "GITHUB_RUN_NUMBER": "13",
        "LIVE_COUNT": "2", "FINDING_COUNT": "0",
        "PREVIEW_JSON": "PRIVATE", "STATE_BUCKET": "PRIVATE",
    }.items():
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize(("result", "live", "findings", "heading"), [
    ("clean", "2", "0", "AWS lab clean"),
    ("drift", "2", "1", "AWS LAB DRIFT DETECTED"),
    ("drift", "1", "2", "AWS LAB DRIFT DETECTED"),
    ("failure", "", "", "AWS LAB RUN FAILED"),
])
def test_live_lab_summary(lab_delivery, connection, monkeypatch, capsys, result, live, findings, heading):
    if result == "failure":
        # Even if the upload failed after a clean scan, discard all partial evidence.
        monkeypatch.setenv("MONITOR_RESULT", "failure")
    else:
        monkeypatch.setenv("LAB_RESULT", result)
        monkeypatch.setenv("LIVE_COUNT", live)
        monkeypatch.setenv("FINDING_COUNT", findings)
        if result == "drift":
            monkeypatch.setenv("ARTIFACT_ID", "")
    assert slack.main() == 0
    client = connection.return_value
    client.request.assert_called_once()
    payload = json.loads(client.request.call_args.args[2])
    assert heading in payload["text"] and "Test |" not in payload["text"]
    assert "Live AWS lab | Ireland (eu-west-1) | Run #13" in str(payload)
    assert "PRIVATE" not in str(payload)
    assert f"<{RUN}|View workflow run>" in str(payload)
    if result == "clean":
        assert f"<{RUN}/artifacts/456|" in str(payload)
        assert "No drift detected." in payload["blocks"][1]["text"]["text"]
    else:
        assert "/artifacts/" not in str(payload)
        assert "No drift detected." not in str(payload)
    if result == "failure":
        assert "Findings:" not in str(payload)
    else:
        assert f"Expected: 2 | Live: {live} | Findings: {findings}" in str(payload)
    assert "Slack confirmed delivery of the live AWS lab notification." in capsys.readouterr().out


@pytest.mark.parametrize("number", ["", "0", "5\nPRIVATE", "123|raw>"])
def test_lab_omits_invalid_run_number(lab_delivery, monkeypatch, number):
    monkeypatch.setenv("GITHUB_RUN_NUMBER", number)
    payload = slack.build_payload(os.environ)
    assert "Run #" not in str(payload)
    assert "PRIVATE" not in str(payload)
    assert f"<{RUN}|View workflow run>" in str(payload)


@pytest.mark.parametrize("changes", [
    {"LAB_RESULT": "drift", "ARTIFACT_ID": ""},
    {"LAB_RESULT": "drift", "FINDING_COUNT": "1"},
    {"LAB_RESULT": "unknown"},
    {"MONITOR_RESULT": "skipped"},
    {"MONITOR_RESULT": "cancelled"},
    {"NOTIFICATION_SOURCE": "unknown"},
    {"ARTIFACT_ID": ""},
    {"ARTIFACT_ID": "123|raw>"},
    {"FINDING_COUNT": "1"},
    {"FINDING_COUNT": "0\nPRIVATE"},
    {"LIVE_COUNT": "1"},
    {"LIVE_COUNT": "3"},
    {"LIVE_COUNT": "PRIVATE"},
])
def test_reject_unsafe_or_inconsistent_lab_result(lab_delivery, connection, monkeypatch, capsys, changes):
    for key, value in changes.items():
        monkeypatch.setenv(key, value)
    assert slack.main() == 1
    connection.assert_not_called()
    assert "PRIVATE" not in capsys.readouterr().err


def read_workflow(name):
    # BaseLoader keeps the GitHub key "on" as text instead of converting it to True.
    return yaml.load((WORKFLOWS / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def test_live_lab_triggers_and_manual_defaults():
    lab = read_workflow("aws-lab-scan.yml")
    access = read_workflow("aws-oidc-test.yml")
    assert set(access["on"]) == {"workflow_dispatch"}
    inputs = lab["on"]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"send_slack", "notify_clean"}
    assert all(i["type"] == "boolean" and i["default"] == "false" for i in inputs.values())
    assert lab["concurrency"] == {"group": "driftctl-aws-lab", "cancel-in-progress": "false"}
    # Other repositories can change both names. Require one exact, shared branch rule.
    guard = access["jobs"]["verify"]["if"]
    assert re.fullmatch(
        r"github\.repository == '[\w.-]+/[\w.-]+' && github\.ref == 'refs/heads/[\w./-]+'", guard
    )
    assert lab["jobs"]["scan"]["if"] == (
        guard + " && (github.event_name == 'workflow_dispatch' || github.event_name == 'schedule')"
    )


def test_live_lab_six_hour_example_preserves_manual_runs():
    source = (WORKFLOWS / "aws-lab-scan.yml").read_text(encoding="utf-8")
    # Test both directions of the documented edit without starting a run.
    disabled = "  # schedule:\n  #   - cron: '17 */6 * * *'"
    enabled = disabled.replace("# ", "")
    assert source.count(disabled) + source.count(enabled) == 1
    manual = yaml.load(source.replace(enabled, disabled), Loader=yaml.BaseLoader)
    scheduled = yaml.load(source.replace(disabled, enabled), Loader=yaml.BaseLoader)
    assert set(manual["on"]) == {"workflow_dispatch"}
    assert scheduled["on"].pop("schedule") == [{"cron": "17 */6 * * *"}]
    assert scheduled == manual


def test_live_lab_separates_aws_and_slack_permissions():
    lab = read_workflow("aws-lab-scan.yml")
    assert lab["permissions"] == {}
    assert set(lab["jobs"]) == {"scan", "notify"}
    scan, notify = lab["jobs"]["scan"], lab["jobs"]["notify"]
    assert scan["environment"] == "aws-drift-lab"
    assert scan["permissions"] == {"contents": "read", "id-token": "write"}
    assert "secrets." not in str(scan) and "slack-notifications" not in str(scan)
    evidence = next(s for s in scan["steps"] if s.get("id") == "evidence")
    assert evidence["if"] == "steps.scan.outputs.result == 'clean'"
    assert evidence["with"]["retention-days"] == "7"
    assert notify["environment"] == "slack-notifications" and notify["needs"] == "scan"
    assert notify["permissions"] == {"contents": "read"}
    assert "aws-drift-lab" not in str(notify) and "vars." not in str(notify)
    assert str(lab).count("secrets.") == 1
    delivery = notify["steps"][-1]["env"]
    assert delivery["SLACK_WEBHOOK_URL"] == "${{ secrets.SLACK_WEBHOOK_URL }}"
    assert delivery["NOTIFICATION_SOURCE"] == "aws-lab"


def test_live_lab_delivery_rules():
    condition = " ".join(read_workflow("aws-lab-scan.yml")["jobs"]["notify"]["if"].split())
    assert "!cancelled() && github.run_attempt == '1' &&" in condition
    assert ("(github.event_name == 'schedule' || "
            "(github.event_name == 'workflow_dispatch' && inputs.send_slack)) &&") in condition
    assert "(needs.scan.result == 'failure' ||" in condition
    assert "(needs.scan.result == 'success' && needs.scan.outputs.result == 'drift')" in condition
    assert ("(needs.scan.result == 'success' && needs.scan.outputs.result == 'clean' && "
            "(github.event_name == 'schedule' || inputs.notify_clean))") in condition
    assert "head_commit" not in condition and "'push'" not in condition
