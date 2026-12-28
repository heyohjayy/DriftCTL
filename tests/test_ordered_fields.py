"""A list is ordered when the service uses its position to determine behavior."""

import json

import pytest

from driftctl.adapters.boto3_snapshots import adapt_boto3_inventory
from driftctl.adapters.terraform_state import adapt_terraform_state
from driftctl.detector import detect_drift, diff_attributes


def _expected(kind, values):
    item = {"mode": "managed", "type": kind, "name": "job", "values": values}
    return adapt_terraform_state({"values": {"root_module": {"resources": [item]}}})


@pytest.mark.parametrize("field", ["command", "entryPoint", "healthCheck"])
def test_ecs_argument_order_matters(field):
    def container(args):
        return {"name": "app", field: {"command": args} if field == "healthCheck" else args}

    args = ["run", "source", "destination"]
    expected = _expected("aws_ecs_task_definition", {
        "family": "job", "revision": 1, "container_definitions": json.dumps([container(args)]),
    })
    task = {"family": "job", "revision": 1, "containerDefinitions": [container(args)]}
    assert not detect_drift(expected, adapt_boto3_inventory({"ECSTaskDefinitions": [task]}))
    task["containerDefinitions"] = [container(["run", "destination", "source"])]
    finding, = detect_drift(expected, adapt_boto3_inventory({"ECSTaskDefinitions": [task]}))
    assert set(finding.changes) == {"container_definitions"}


def test_lambda_layer_order_survives_both_adapters():
    state = _expected("aws_lambda_function", {"function_name": "job", "layers": ["z", "a"]})
    live = adapt_boto3_inventory({"LambdaFunctions": [
        {"FunctionName": "job", "Layers": [{"Arn": "a"}, {"Arn": "z"}]},
    ]})
    finding, = detect_drift(state, live)
    assert finding.changes["layers"] == {"expected": ["z", "a"], "live": ["a", "z"]}


def test_rule_order_and_environment_order_do_not_matter():
    rules = [{"protocol": "tcp", "from_port": port} for port in (22, 443)]
    variables = [{"name": key, "value": "value"} for key in ("A", "B")]
    assert not diff_attributes({"ingress": rules}, {"ingress": rules[::-1]})
    assert not diff_attributes({"environment": variables}, {"environment": variables[::-1]})


def test_ecs_placement_strategy_priority_matters():
    from driftctl.adapters.ecs import placement_strategy

    steps = [{"type": "spread", "field": "instanceId"}, {"type": "binpack", "field": "cpu"}]
    assert diff_attributes({"placement_strategy": placement_strategy(steps)},
                           {"placement_strategy": placement_strategy(steps[::-1])})


def test_load_balancer_actions_follow_priority_in_both_adapters():
    from driftctl.adapters.boto3_snapshots import _actions_live
    from driftctl.adapters.terraform_state import _actions

    before = [{"type": "authenticate-oidc", "order": 1}, {"type": "forward", "order": 2}]
    after = [{"Type": "forward", "Order": 2}, {"Type": "authenticate-oidc", "Order": 1}]
    expected = _actions(before, {})
    assert [item["type"] for item in expected] == ["authenticate-oidc", "forward"]
    assert expected == _actions_live(after, {})
    after[0]["Order"], after[1]["Order"] = 1, 2
    assert expected != _actions_live(after, {})
