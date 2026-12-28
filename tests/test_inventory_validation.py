"""Detect incomplete inventories before producing a clean report."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from driftctl.adapters.terraform_state import adapt_terraform_state_with_diagnostics
from driftctl.cli import app
from driftctl.collectors.aws import AwsCollectionError, AwsInventoryCollector


EMPTY = {"values": {"root_module": {"resources": []}}}


def _scan(tmp_path, monkeypatch, state, live):
    monkeypatch.chdir(tmp_path)
    Path("state.json").write_text(json.dumps(state), encoding="utf-8")
    Path("live.json").write_text(json.dumps(live), encoding="utf-8")
    return CliRunner().invoke(app, [
        "scan", "--expected", "state.json", "--live", "live.json",
        "--report", "report.md", "--audit", "events.jsonl",
    ])


@pytest.mark.parametrize("state,live", [
    ({"resources": []}, {}),
    ({"values": {}}, {}),
    ({"values": {"root_module": {"resources": {}}}}, {}),
    ({"values": {"root_module": {"child_modules": [{"resources": [{}]}]}}}, {}),
    (EMPTY, {"LambdaFunctions": [{"FunctionName": "app", "Environment": {"Error": {"Message": "unavailable"}}}]}),
    (EMPTY, {"VPCs": []}),
    (EMPTY, {"Vpcs": [], "VPCs": [{"VpcId": "vpc-1"}]}),
    (EMPTY, {"Vpcs": {}}),
    (EMPTY, {"Vpcs": [{}]}),
    (EMPTY, {"Vpcs": [{"VpcId": "vpc-1", "Tags": ["wrong"]}]}),
    (EMPTY, {"RecordSets": {"Z1": [{"Name": "app.example", "Type": "A"}]}}),
    (EMPTY, {"Listeners": {"lb": [{"ListenerArn": "listener"}]}}),
    (EMPTY, {"ListenerRules": {"listener": [{"RuleArn": "rule"}]}}),
    (EMPTY, {"LambdaFunctions": [{"FunctionName": "app", "Environment": {"Variables": []}}]}),
    (EMPTY, {"Reservations": [{"instances": []}]}),
    (EMPTY, {"Vpcs": [], "NextToken": "next"}),
    (EMPTY, {"SecurityGroups": [None]}),
    (EMPTY, []),
])
def test_bad_inventory_stops_scan(tmp_path, monkeypatch, state, live):
    result = _scan(tmp_path, monkeypatch, state, live)
    assert result.exit_code == 1 and "Scan failed" in result.output
    assert "No drift" not in result.output
    assert not Path("report.md").exists() and not Path("events.jsonl").exists()


@pytest.mark.parametrize("live", [{}, {"Vpcs": [], "SecurityGroups": []}])
def test_explicitly_empty_inventories_are_valid(tmp_path, monkeypatch, live):
    result = _scan(tmp_path, monkeypatch, EMPTY, live)
    assert result.exit_code == 0, result.output
    assert "No drift detected" in result.output


@pytest.mark.parametrize("kind", [
    "aws_s3_bucket_server_side_encryption_configuration", "aws_s3_bucket_public_access_block",
])
def test_s3_child_without_parent_is_visible(tmp_path, monkeypatch, kind):
    child = {"mode": "managed", "type": kind, "address": f"{kind}.example",
             "name": "example", "values": {"bucket": "orphan"}}
    state = {"values": {"root_module": {"resources": [child]}}}
    diagnostic, = adapt_terraform_state_with_diagnostics(state).diagnostics
    assert diagnostic.resource_address == child["address"] and "bucket" in diagnostic.message
    result = _scan(tmp_path, monkeypatch, state, {})
    assert result.exit_code == 1 and child["address"] in result.output
    assert "No drift detected" not in result.output


@pytest.mark.parametrize("stage", ["clusters", "services", "missing_service", "bad_service", "capacityProviders", "no_providers", "list", "task"])
def test_unresolved_ecs_batch_does_not_pass_as_empty(stage):
    client = Mock()
    pages = {
        "list_clusters": [{"clusterArns": ["cluster"]}],
        "list_services": [{"serviceArns": ["app", "other"]}],
        "list_task_definitions": [{"taskDefinitionArns": []}],
    }
    client.get_paginator.side_effect = lambda op: Mock(paginate=Mock(return_value=pages[op]))
    client.describe_clusters.return_value = {"clusters": [{"clusterArn": "cluster"}]}
    services = [{"serviceArn": "app"}, {"serviceArn": "other"}]
    client.describe_services.return_value = {"services": services}
    client.describe_capacity_providers.return_value = {"capacityProviders": []}
    failure = [{"arn": "other", "reason": "MISSING", "detail": "internal-only"}]
    if stage == "clusters":
        client.describe_clusters.return_value = {"clusters": [], "failures": failure}
    elif stage in ("services", "missing_service"):
        client.describe_services.return_value = {"services": services[:1],
                                                 "failures": failure if stage == "services" else []}
    elif stage == "bad_service":
        client.describe_services.return_value = {"services": [None]}
    elif stage == "list":
        pages["list_services"] = [{}]
    elif stage == "task":
        pages["list_task_definitions"] = [{"taskDefinitionArns": ["web:1"]}]
        client.describe_task_definition.return_value = {"taskDefinition": {"taskDefinitionArn": "other:1"}}
    elif stage == "no_providers":
        client.describe_capacity_providers.return_value = {}
    else:
        client.describe_capacity_providers.return_value = {"failures": failure}
    with pytest.raises(AwsCollectionError, match="ECS") as failure_info:
        AwsInventoryCollector(None, None, ecs_client=client)._ecs({})
    assert "internal-only" not in str(failure_info.value)
