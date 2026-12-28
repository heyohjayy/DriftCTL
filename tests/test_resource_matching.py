"""Resource identity must survive duplicate display names and changes in input order."""

from itertools import product

import pytest

from driftctl.adapters.boto3_snapshots import adapt_boto3_inventory
from driftctl.adapters.terraform_state import adapt_terraform_state
from driftctl.detector import detect_drift
from driftctl.models import DriftType, Severity
from driftctl.severity_rules import classify_finding, default_rules


def terraform(kind, *rows):
    resources = [
        {"address": f"{kind}.item{i}", "name": f"item{i}", "mode": "managed",
         "type": kind, "values": values}
        for i, values in enumerate(rows)
    ]
    return adapt_terraform_state({"values": {"root_module": {"resources": resources}}})


@pytest.mark.parametrize("flip_expected,flip_live", product((False, True), repeat=2))
def test_public_ssh_cannot_hide_behind_another_group_named_web(flip_expected, flip_live):
    expected = terraform(
        "aws_security_group",
        {"name": "web", "id": "sg-a", "vpc_id": "vpc-a"},
        {"name": "web", "id": "sg-b", "vpc_id": "vpc-b"},
    )
    public_ssh = {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22,
                  "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}
    live = adapt_boto3_inventory({"SecurityGroups": [
        {"GroupName": "web", "GroupId": "sg-a", "VpcId": "vpc-a", "IpPermissions": [public_ssh]},
        {"GroupName": "web", "GroupId": "sg-b", "VpcId": "vpc-b"},
    ]})
    if flip_expected:
        expected.reverse()
    if flip_live:
        live.reverse()

    finding, = detect_drift(expected, live)
    classify_finding(finding, default_rules())
    assert finding.drift_type is DriftType.MODIFIED
    assert finding.severity is Severity.CRITICAL
    assert finding.expected.source_address == "aws_security_group.item0"
    assert finding.live.attributes["vpc_id"] == "vpc-a"
    assert set(finding.changes) == {"ingress"}


def test_replacement_vpc_with_same_name_and_cidr_is_detected():
    expected = terraform("aws_vpc", {"id": "vpc-a", "tags": {"Name": "app"}, "cidr_block": "10.0.0.0/16"})
    live = adapt_boto3_inventory({"Vpcs": [
        {"VpcId": "vpc-b", "Tags": {"Name": "app"}, "CidrBlock": "10.0.0.0/16"}
    ]})
    assert [item.drift_type for item in detect_drift(expected, live)] == [
        DriftType.MISSING, DriftType.UNMANAGED,
    ]


def test_renamed_vpc_with_same_id_is_one_tag_change():
    expected = terraform("aws_vpc", {"id": "vpc-a", "tags": {"Name": "old"}})
    live = adapt_boto3_inventory({"Vpcs": [{"VpcId": "vpc-a", "Tags": {"Name": "new"}}]})
    finding, = detect_drift(expected, live)
    assert finding.drift_type is DriftType.MODIFIED
    assert set(finding.changes) == {"tags"}


@pytest.mark.parametrize("side", ["expected", "live"])
def test_ambiguous_names_without_ids_stop_the_comparison(side):
    one = terraform("aws_vpc", {"tags": {"Name": "shared"}})
    with pytest.raises(ValueError, match=rf"(?i)ambiguous.*{side}.*shared"):
        detect_drift(one * 2 if side == "expected" else one, one * 2 if side == "live" else one)


def test_mixed_inventory_never_guesses_which_id_matches_a_name():
    expected = terraform("aws_security_group", {"name": "web"})
    live = adapt_boto3_inventory({"SecurityGroups": [
        {"GroupName": "web", "GroupId": "sg-a"}, {"GroupName": "web", "GroupId": "sg-b"},
    ]})
    with pytest.raises(ValueError, match="Ambiguous live resource"):
        detect_drift(expected, live)
    assert detect_drift(expected, live[:1]) == []


def test_repeated_id_rejected_even_with_different_names():
    live = adapt_boto3_inventory({"Vpcs": [
        {"VpcId": "vpc-1", "Tags": {"Name": name}} for name in ("one", "two")
    ]})
    with pytest.raises(ValueError, match="Ambiguous live resource.*vpc-1"):
        detect_drift([], live)


def test_two_zones_and_weighted_records_can_have_identical_names():
    live = adapt_boto3_inventory({
        "HostedZones": [{"Id": zone, "Name": "example.test."} for zone in ("Z1", "Z2")],
        "RecordSets": {zone: [
            {"Name": "api.example.test.", "Type": "A", "SetIdentifier": color}
            for color in ("red", "blue")
        ] for zone in ("Z1", "Z2")},
    })
    assert len(detect_drift([], live)) == 6
    assert detect_drift(live, reversed(live)) == []


def test_incomplete_duplicate_on_same_side_fails_even_with_one_id():
    one = {"name": "web", "id": "sg-A"}
    unknown = {"name": "web"}
    for group_pair in ((one, unknown), (unknown, one)):
        with pytest.raises(ValueError, match="Ambiguous expected resource.*web"):
            detect_drift(terraform("aws_security_group", *group_pair), [])


@pytest.mark.parametrize("reverse", [False, True])
def test_cli_reports_the_right_group_and_rejects_ambiguous_inputs(tmp_path, reverse):
    import json

    from typer.testing import CliRunner

    from driftctl.audit import verify_audit_log
    from driftctl.cli import app

    state, live, report, log = (tmp_path / name for name in ("state.json", "live.json", "report.md", "audit.jsonl"))
    groups = [
        {"type": "aws_security_group", "name": key, "address": f"aws_security_group.{key}",
         "mode": "managed", "values": {"name": "web", "id": f"sg-{key}", "vpc_id": f"vpc-{key}"}}
        for key in "ab"
    ]
    state.write_text(json.dumps({"values": {"root_module": {"resources": groups}}}), encoding="utf-8")
    current = [
        {"GroupName": "web", "GroupId": "sg-a", "VpcId": "vpc-a", "IpPermissions": [
            {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]},
        ]},
        {"GroupName": "web", "GroupId": "sg-b", "VpcId": "vpc-b"},
    ]
    if reverse:
        current.reverse()
    live.write_text(json.dumps({"SecurityGroups": current}), encoding="utf-8")
    args = ["scan", "--expected", str(state), "--live", str(live),
            "--report", str(report), "--audit", str(log)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2, result.output
    assert "web (sg-a)" in report.read_text(encoding="utf-8")
    verify_audit_log(log)
    events = [json.loads(line) for line in log.read_bytes().splitlines()]
    assert events[0]["finding_count"] == 1
    assert events[1]["finding"]["severity"] == "critical"
    assert events[1]["finding"]["expected"]["source_address"] == "aws_security_group.a"
    assert events[2]["resource"] == events[3]["resource"] == "aws:security_group:web (sg-a)"

    current[1]["GroupId"] = current[0]["GroupId"]
    live.write_text(json.dumps({"SecurityGroups": current}), encoding="utf-8")
    before = report.read_bytes(), log.read_bytes()
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert "Ambiguous live resource" in result.output
    assert (report.read_bytes(), log.read_bytes()) == before


def test_same_name_iam_role_replacement_uses_unique_id():
    expected = terraform("aws_iam_role", {"name": "app", "unique_id": "old"})
    live = adapt_boto3_inventory({"IamRoles": [{"RoleName": "app", "RoleId": "new"}]})
    assert [item.drift_type for item in detect_drift(expected, live)] == [
        DriftType.MISSING, DriftType.UNMANAGED,
    ]
