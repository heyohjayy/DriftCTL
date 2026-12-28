"""Compare only the fields that apply to the protocol of each network ACL entry."""

import pytest

from driftctl.adapters.boto3_snapshots import adapt_boto3_inventory
from driftctl.adapters.terraform_state import adapt_terraform_state
from driftctl.detector import detect_drift


def _state(rule, standalone):
    parent = {"id": "acl-1"}
    resources = [{"type": "aws_network_acl", "mode": "managed", "name": "test", "values": parent}]
    if standalone:
        resources.append({
            "type": "aws_network_acl_rule", "mode": "managed", "name": "test",
            "values": {"network_acl_id": "acl-1", "rule_number": 100, "rule_action": "allow", **rule},
        })
    else:
        parent["ingress"] = [{"rule_no": 100, "action": "allow", **rule}]
    return adapt_terraform_state({"values": {"root_module": {"resources": resources}}})


def _live(protocol, **fields):
    entry = {"RuleNumber": 100, "Protocol": protocol, "RuleAction": "allow", **fields}
    return adapt_boto3_inventory({"NetworkAcls": [{"NetworkAclId": "acl-1", "Entries": [entry]}]})


@pytest.mark.parametrize("standalone", [True, False])
@pytest.mark.parametrize("protocol,number", [("6", "6"), ("tcp", "6"), ("udp", "17")])
def test_port_range_change(standalone, protocol, number):
    expected = _state({"protocol": protocol, "from_port": 443, "to_port": 443}, standalone)
    assert not detect_drift(expected, _live(number, PortRange={"From": 443, "To": 443}))
    finding, = detect_drift(expected, _live(number, PortRange={"From": 1, "To": 65535}))
    assert finding.changes["entries"]["expected"][0]["from_port"] == 443
    assert finding.changes["entries"]["live"][0]["to_port"] == 65535


@pytest.mark.parametrize("standalone", [True, False])
@pytest.mark.parametrize("protocol,number", [("1", "1"), ("icmp", "1"), ("icmpv6", "58")])
def test_icmp_type_and_code(standalone, protocol, number):
    expected = _state({"protocol": protocol, "icmp_type": 8, "icmp_code": 0}, standalone)
    assert not detect_drift(expected, _live(number, IcmpTypeCode={"Type": 8, "Code": 0}))
    for typ, code in [(8, -1), (0, 0)]:
        finding, = detect_drift(expected, _live(number, IcmpTypeCode={"Type": typ, "Code": code}))
        assert set(finding.changes) == {"entries"}


def test_all_protocols_ignore_placeholder_ports_and_icmp_fields():
    expected = _state({"protocol": "-1", "from_port": 0, "to_port": 0, "icmp_type": 0}, False)
    assert not detect_drift(expected, _live("-1"))
