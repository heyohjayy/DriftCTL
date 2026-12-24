"""The lab scan must use real state IDs and keep private inputs off GitHub."""

import io
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import aws_lab_scan as lab


@pytest.fixture
def state():
    def resource(kind, **values):
        return {"address": kind + ".driftctl_example", "mode": "managed", "type": kind,
                "name": "driftctl_example", "values": values}

    vpc = resource("aws_vpc", id="vpc-abc", cidr_block="10.254.0.0/16",
                   tags={"Name": "driftctl-example-vpc", "Project": "DriftCTLExample"})
    sg = resource("aws_security_group", id="sg-def", vpc_id="vpc-abc",
                  name="driftctl-example-closed-sg", ingress=[], egress=[],
                  tags={"Project": "DriftCTLExample"})
    return {"values": {"root_module": {"resources": [vpc, sg]}}}


@pytest.fixture
def aws(monkeypatch, tmp_path, state):
    client = Mock()
    client.get_caller_identity.return_value = {
        "Arn": "arn:aws:sts::123456789012:assumed-role/DriftCTL-GitHubActions-ReadOnly/DriftCTL-123"
    }
    client.describe_vpcs.return_value = {"Vpcs": [{
        "VpcId": "vpc-abc", "CidrBlock": "10.254.0.0/16",
        "Tags": [{"Key": "Name", "Value": "driftctl-example-vpc"},
                 {"Key": "Project", "Value": "DriftCTLExample"}],
    }]}
    client.describe_security_groups.return_value = {"SecurityGroups": [{
        "GroupId": "sg-def", "VpcId": "vpc-abc", "GroupName": "driftctl-example-closed-sg",
        "Tags": [{"Key": "Project", "Value": "DriftCTLExample"}],
        "IpPermissions": [], "IpPermissionsEgress": [],
    }]}
    session = Mock()
    session.client.return_value = client
    monkeypatch.setattr(lab.boto3, "Session", lambda region_name: session)
    monkeypatch.setattr(lab, "read_state", lambda *args: state)
    for name, value in {
        "EXPECTED_ACCOUNT": "123456789012", "GITHUB_RUN_ID": "123", "STATE_BUCKET": "test",
        "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(tmp_path / "out"),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
    }.items():
        monkeypatch.setenv(name, value)
    return client


def test_read_only_exact_key_and_local_state(monkeypatch, state, tmp_path):
    s3 = Mock()
    s3.get_object.return_value = {"Body": io.BytesIO(b"private state")}
    run = Mock(return_value=SimpleNamespace(returncode=0, stdout=json.dumps(state)))
    monkeypatch.setattr(lab.subprocess, "run", run)
    assert lab.read_state(s3, "test", "123456789012", tmp_path) == state
    s3.get_object.assert_called_once_with(Bucket="test", Key="development/terraform.tfstate",
                                        ExpectedBucketOwner="123456789012")
    assert run.call_args.args[0][-3:] == ["show", "-json", str(tmp_path / "lab.tfstate")]
    assert run.call_args.kwargs["capture_output"]


def test_clean_only_publishes_summary_and_audit(aws, tmp_path):
    assert lab.main() == 0
    aws.describe_vpcs.assert_called_once_with(Filters=[{"Name": "vpc-id", "Values": ["vpc-abc"]}])
    aws.describe_security_groups.assert_called_once_with(Filters=[{"Name": "group-id", "Values": ["sg-def"]}])
    assert (tmp_path / "out").read_text().splitlines() == [
        "result=clean", "live_count=2", "finding_count=0",
    ]
    assert "Live: 2 | Findings: 0" in (tmp_path / "summary").read_text()
    assert {p.name for p in tmp_path.iterdir()} == {"out", "summary", "clean-evidence"}
    evidence = tmp_path / "clean-evidence"
    assert {p.name for p in evidence.iterdir()} == {"events.jsonl", "report.md"}
    assert "No drift detected." in (evidence / "report.md").read_text()
    lab.verify_audit_log(evidence / "events.jsonl")
    for path in evidence.iterdir():
        assert "vpc-abc" not in path.read_text()


@pytest.mark.parametrize("case", ["tag", "missing"])
def test_real_cli_drift_is_private(aws, tmp_path, capsys, case):
    if case == "tag":
        aws.describe_security_groups.return_value["SecurityGroups"][0]["Tags"][0]["Value"] = "PRIVATE"
    else:
        aws.describe_security_groups.return_value = {"SecurityGroups": []}
    assert lab.main() == 0
    live_count = 2 if case == "tag" else 1
    assert (tmp_path / "out").read_text().splitlines() == [
        "result=drift", f"live_count={live_count}", "finding_count=1",
    ]
    assert "Findings: 1" in (tmp_path / "summary").read_text()
    assert "PRIVATE" not in capsys.readouterr().out + (tmp_path / "summary").read_text()
    assert {p.name for p in tmp_path.iterdir()} == {"out", "summary"}


@pytest.mark.parametrize("case", ["role", "wrong-state", "denied", "partial", "cli", "audit"])
def test_failures_are_never_clean(aws, state, tmp_path, capsys, monkeypatch, case):
    if case == "role":
        aws.get_caller_identity.return_value["Arn"] = "root"
    elif case == "wrong-state":
        state["values"]["root_module"]["resources"].pop()
    elif case == "denied":
        aws.describe_vpcs.side_effect = RuntimeError("PRIVATE")
    elif case == "partial":
        aws.describe_vpcs.return_value["NextToken"] = "PRIVATE"
    elif case == "cli":
        monkeypatch.setattr(lab, "scan", lambda *args: 1)
    else:
        original = lab.scan

        def corrupt(directory, expected, live):
            result = original(directory, expected, live)
            (directory / "events.jsonl").write_text("PRIVATE")
            return result

        monkeypatch.setattr(lab, "scan", corrupt)
    assert lab.main() == 1
    assert "PRIVATE" not in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
