"""Normalize inline Terraform rules, standalone rules and AWS network ACL entries."""

from typing import Any


_PROTOCOLS = {"tcp": "6", "udp": "17", "icmp": "1", "icmpv6": "58", "ipv6-icmp": "58", "all": "-1"}


def acl_entry(rule: dict[str, Any]) -> dict[str, Any]:
    protocol = str(rule.get("protocol", rule.get("Protocol"))).lower()
    protocol = _PROTOCOLS.get(protocol, protocol)
    entry = {
        "egress": bool(rule.get("egress", rule.get("Egress"))),
        "rule_number": rule.get("rule_no", rule.get("rule_number", rule.get("RuleNumber"))),
        "protocol": protocol,
        "action": rule.get("rule_action", rule.get("action", rule.get("RuleAction"))),
        "cidr_block": rule.get("cidr_block", rule.get("CidrBlock")) or None,
        "ipv6_cidr_block": rule.get("ipv6_cidr_block", rule.get("Ipv6CidrBlock")) or None,
    }
    if protocol in {"6", "17"}:
        ports = rule.get("PortRange") or {}
        entry["from_port"] = rule.get("from_port", ports.get("From"))
        entry["to_port"] = rule.get("to_port", ports.get("To"))
    elif protocol in {"1", "58"}:
        icmp = rule.get("IcmpTypeCode") or {}
        entry["icmp_type"] = rule.get("icmp_type", icmp.get("Type"))
        entry["icmp_code"] = rule.get("icmp_code", icmp.get("Code"))
    return entry
