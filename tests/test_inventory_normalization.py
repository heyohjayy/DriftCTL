"""Check equivalent Terraform and AWS representations, including genuine changes."""

import pytest

from driftctl.adapters.boto3_snapshots import adapt_boto3_inventory
from driftctl.adapters.terraform_state import adapt_terraform_state
from driftctl.detector import detect_drift
from driftctl.scoping import filter_snapshots_by_tag_scope


def expected(*entries):
    resources = [
        {"mode": "managed", "type": kind, "name": f"item{i}", "values": values}
        for i, (kind, values) in enumerate(entries)
    ]
    return adapt_terraform_state({"values": {"root_module": {"resources": resources}}})


def test_untagged_subnets_in_one_vpc_and_database_use_resource_specific_names():
    state = expected(
        ("aws_subnet", {"id": "subnet-a", "vpc_id": "vpc-1"}),
        ("aws_subnet", {"id": "subnet-b", "vpc_id": "vpc-1"}),
        ("aws_db_instance", {"id": "db-ABCD", "identifier": "app-db"}),
    )
    live = adapt_boto3_inventory({
        "Subnets": [{"SubnetId": f"subnet-{key}", "VpcId": "vpc-1"} for key in "ba"],
        "DBInstances": [{"DBInstanceIdentifier": "app-db"}],
    })
    assert {s.identity.name for s in state} == {"subnet-a", "subnet-b", "app-db"}
    assert detect_drift(state, live) == []


@pytest.mark.parametrize("algorithm,key", [("AES256", None), ("aws:kms", "key-a")])
def test_bucket_encryption_compares_algorithm_and_key(algorithm, key):
    settings = {"sse_algorithm": algorithm, "kms_master_key_id": key}
    state = expected(
        ("aws_s3_bucket", {"bucket": "example"}),
        ("aws_s3_bucket_server_side_encryption_configuration", {
            "bucket": "example", "rule": [{"apply_server_side_encryption_by_default": [settings]}],
        }),
    )
    live_settings = {"SSEAlgorithm": algorithm}
    if key:
        live_settings["KMSMasterKeyID"] = key
    live = {"Buckets": [{"Name": "example", "BucketEncryption": {
        "Rules": [{"ApplyServerSideEncryptionByDefault": live_settings}],
    }}]}
    assert detect_drift(state, adapt_boto3_inventory(live)) == []
    live_settings.update(SSEAlgorithm="aws:kms", KMSMasterKeyID="key-b")
    finding, = detect_drift(state, adapt_boto3_inventory(live))
    assert set(finding.changes) == {"encryption"}


@pytest.mark.parametrize("field,value", [("DNSName", "new.test."), ("HostedZoneId", "Z3"),
                                         ("EvaluateTargetHealth", False)])
def test_alias_record_with_null_records(field, value):
    state = expected(
        ("aws_route53_zone", {"zone_id": "Z1", "name": "example.test"}),
        ("aws_route53_record", {
            "zone_id": "Z1", "name": "www.example.test", "type": "A", "records": None, "ttl": 0,
            "alias": [{"name": "lb.test", "zone_id": "Z2", "evaluate_target_health": True}],
        }),
    )
    target = {"DNSName": "lb.test.", "HostedZoneId": "Z2", "EvaluateTargetHealth": True}
    live = {
        "HostedZones": [{"Id": "/hostedzone/Z1", "Name": "example.test."}],
        "RecordSets": {"/hostedzone/Z1": [
            {"Name": "www.example.test.", "Type": "A", "AliasTarget": target},
        ]},
    }
    assert detect_drift(state, adapt_boto3_inventory(live)) == []
    target[field] = value
    finding, = detect_drift(state, adapt_boto3_inventory(live))
    assert set(finding.changes) == {"alias"}


def test_log_retention_distinguishes_unlimited_from_finite():
    state = expected(("aws_cloudwatch_log_group", {"name": "logs", "retention_in_days": 0}))
    group = {"logGroupName": "logs"}
    assert detect_drift(state, adapt_boto3_inventory({"LogGroups": [group]})) == []
    group["retentionInDays"] = 14
    finding, = detect_drift(state, adapt_boto3_inventory({"LogGroups": [group]}))
    assert set(finding.changes) == {"retention_in_days"}


def test_inline_group_acl_and_ipv6_route_match_and_changes_remain_visible():
    state = expected(
        ("aws_security_group", {"id": "sg-a", "ingress": [{"protocol": "-1", "self": True}]}),
        ("aws_network_acl", {"id": "acl-a", "subnet_ids": ["s1", "s2"]}),
        ("aws_network_acl_association", {"network_acl_id": "acl-a", "subnet_id": "s1"}),
        ("aws_route_table", {"id": "rt-a", "route": [{"ipv6_cidr_block": "::/0", "gateway_id": "igw-a"}]}),
    )
    live = {
        "SecurityGroups": [{"GroupId": "sg-a", "IpPermissions": [
            {"IpProtocol": "-1", "UserIdGroupPairs": [{"GroupId": "sg-a"}]},
        ]}],
        "NetworkAcls": [{"NetworkAclId": "acl-a", "Associations": [{"SubnetId": "s1"}, {"SubnetId": "s2"}]}],
        "RouteTables": [{"RouteTableId": "rt-a", "Routes": [
            {"DestinationIpv6CidrBlock": "::/0", "GatewayId": "igw-a"},
        ]}],
    }
    assert detect_drift(state, adapt_boto3_inventory(live)) == []
    live["SecurityGroups"][0]["IpPermissions"].clear()
    live["NetworkAcls"][0]["Associations"].pop()
    live["RouteTables"][0]["Routes"].clear()
    assert {k for f in detect_drift(state, adapt_boto3_inventory(live)) for k in f.changes} == {
        "ingress", "associations", "routes",
    }


def test_provider_defaults_and_null_tags_are_safe_to_filter():
    scope = {"Project": "lab"}
    state = expected(("aws_vpc", {"id": "v1", "tags": None, "tags_all": scope}),
                     ("aws_vpc", {"id": "v2", "tags": None}))
    live = adapt_boto3_inventory({"Vpcs": [{"VpcId": "v1", "Tags": scope}, {"VpcId": "v2", "Tags": None}]})
    for items in (state, live):
        assert filter_snapshots_by_tag_scope(items, scope) == items[:1]
    assert detect_drift(state, live) == []


def test_eks_cluster_tags_only_affect_scope_for_untagged_workers():
    scope = {"Project": "lab"}
    state = expected(
        ("aws_eks_cluster", {"name": "app", "tags_all": scope}),
        ("aws_eks_node_group", {"cluster_name": "app", "node_group_name": "worker"}),
    )
    worker = {"clusterName": "app", "nodegroupName": "worker", "tags": {}}
    payload = {"EKSClusters": [{"name": "app", "tags": scope}], "EKSNodegroups": [worker]}
    live = adapt_boto3_inventory(payload)
    for items in (state, live):
        assert len(filter_snapshots_by_tag_scope(items, scope)) == 2
        assert items[1].attributes["tags"] == {}
    assert detect_drift(state, live) == []
    worker["tags"] = scope
    finding, = detect_drift(state, adapt_boto3_inventory(payload))
    assert set(finding.changes) == {"tags"}


def test_non_application_load_balancers_do_not_leave_orphan_listeners_or_rules():
    live = adapt_boto3_inventory({
        "LoadBalancers": [{"LoadBalancerArn": "lb", "Type": "network"}],
        "Listeners": {"lb": [{"ListenerArn": "listener", "Protocol": "TCP", "Port": 80}]},
        "ListenerRules": {"listener": [{"RuleArn": "rule", "Priority": "1"}]},
        "TargetGroups": [{"TargetGroupArn": "tg", "TargetGroupName": "web", "Protocol": "TCP"}],
    })
    state = expected(
        ("aws_lb", {"arn": "lb", "load_balancer_type": "network"}),
        ("aws_lb_listener", {"arn": "listener", "load_balancer_arn": "lb", "protocol": "TCP"}),
        ("aws_lb_listener_rule", {"arn": "rule", "listener_arn": "listener", "priority": 1}),
        ("aws_lb_target_group", {"arn": "tg", "name": "web", "protocol": "TCP"}),
    )
    assert live == state == []


def test_example_bucket_matches_aws_and_reports_loss_of_public_access_protection():
    import json
    from pathlib import Path

    examples = Path(__file__).resolve().parents[1] / "examples"
    state = adapt_terraform_state(json.loads((examples / "expected.json").read_text(encoding="utf-8")))
    bucket = json.loads((examples / "live.json").read_text(encoding="utf-8"))["Buckets"][0]
    managed = [snapshot for snapshot in state if snapshot.identity.name == bucket["Name"]]
    bucket["BucketEncryption"]["Rules"] = [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]
    finding, = detect_drift(managed, adapt_boto3_inventory({"Buckets": [bucket]}))
    assert set(finding.changes) == {"public_access_block"}
    bucket["PublicAccessBlockConfiguration"]["BlockPublicPolicy"] = True
    assert detect_drift(managed, adapt_boto3_inventory({"Buckets": [bucket]})) == []


def test_database_rename_changes_identifier_and_replacement_changes_identity():
    state = expected(("aws_db_instance", {"id": "db-ABCD", "identifier": "app-db"}))
    database = {"DbiResourceId": "db-ABCD", "DBInstanceIdentifier": "app-db"}
    assert detect_drift(state, adapt_boto3_inventory({"DBInstances": [database]})) == []
    database["DBInstanceIdentifier"] = "renamed-db"
    finding, = detect_drift(state, adapt_boto3_inventory({"DBInstances": [database]}))
    assert set(finding.changes) == {"identifier"}
    database.update(DBInstanceIdentifier="app-db", DbiResourceId="db-NEW")
    assert len(detect_drift(state, adapt_boto3_inventory({"DBInstances": [database]}))) == 2
