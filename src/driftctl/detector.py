"""Pure comparison logic for normalized resource snapshots."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from driftctl.models import DriftType, Finding, ResourceSnapshot


_Key = tuple[str, str, str, str]


def _index(snapshots: Iterable[ResourceSnapshot], side: str) -> dict[_Key, ResourceSnapshot]:
    indexed: dict[_Key, ResourceSnapshot] = {}
    by_name: dict[str, ResourceSnapshot] = {}
    for snapshot in snapshots:
        identity = snapshot.identity
        kind = "id" if identity.resource_id else "name"
        key = (identity.provider, identity.resource_type, kind, identity.resource_id or identity.name)
        same_name = by_name.get(identity.key)
        conflict = indexed.get(key)
        if same_name and (not identity.resource_id or not same_name.identity.resource_id):
            conflict = same_name
        if conflict:
            first = conflict.source_address or conflict.identity.reference
            second = snapshot.source_address or identity.reference
            raise ValueError(
                f"Ambiguous {side} resource {identity.reference}. "
                f"Conflicting entries: {first} and {second}. Supply distinct resource IDs."
            )
        indexed[key] = snapshot
        by_name[identity.key] = snapshot
    return indexed


def _match_partial_inventory(
    source: dict[_Key, ResourceSnapshot], other: dict[_Key, ResourceSnapshot], other_side: str,
) -> None:
    """Allow older inventories without IDs to match one unclaimed resource by name."""
    candidates: dict[str, list[_Key]] = defaultdict(list)
    for key in other:
        if key[2] == "id":
            candidates[other[key].identity.key].append(key)
    for key in source.keys() - other.keys():
        if key[2] != "name":
            continue
        name = source[key].identity.key
        matches = candidates.get(name, [])
        if len(matches) > 1:
            ids = ", ".join(sorted(match[3] for match in matches))
            raise ValueError(
                f"Ambiguous {other_side} resource {name}. "
                f"Matching IDs: {ids}. Supply resource IDs on both sides."
            )
        if matches and matches[0] not in source:
            source[matches[0]] = source.pop(key)


def detect_drift(expected: Iterable[ResourceSnapshot], live: Iterable[ResourceSnapshot]) -> list[Finding]:
    expected_by_key = _index(expected, "expected")
    live_by_key = _index(live, "live")
    _match_partial_inventory(expected_by_key, live_by_key, "live")
    _match_partial_inventory(live_by_key, expected_by_key, "expected")
    findings: list[Finding] = []

    for key in sorted(expected_by_key.keys() - live_by_key.keys()):
        snapshot = expected_by_key[key]
        findings.append(Finding(DriftType.MISSING, snapshot.identity, snapshot.category, expected=snapshot))
    for key in sorted(live_by_key.keys() - expected_by_key.keys()):
        snapshot = live_by_key[key]
        if snapshot.provider_managed:
            continue
        findings.append(Finding(DriftType.UNMANAGED, snapshot.identity, snapshot.category, live=snapshot))
    for key in sorted(expected_by_key.keys() & live_by_key.keys()):
        before, after = expected_by_key[key], live_by_key[key]
        changes = diff_attributes(before.attributes, after.attributes)
        if changes:
            findings.append(Finding(
                DriftType.MODIFIED,
                before.identity if before.identity.resource_id else after.identity,
                before.category,
                expected=before,
                live=after,
                changes=changes,
            ))
    return findings


def diff_attributes(expected: dict[str, Any], live: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Compare normalized attributes without losing the order of commands or layers."""
    changes: dict[str, dict[str, Any]] = {}
    for key in sorted(expected.keys() | live.keys()):
        expected_value = expected.get(key)
        live_value = live.get(key)
        if _canonical(expected_value, key) != _canonical(live_value, key):
            changes[key] = {"expected": expected_value, "live": live_value}
    return changes


# Preserve sequence by default. Only these fields represent unordered collections.
_UNORDERED_FIELDS = {
    "ingress", "egress", "entries", "associations", "routes", "cidr_blocks",
    "ipv6_cidr_blocks", "prefix_list_ids", "security_groups", "security_group_ids",
    "vpc_security_group_ids", "subnet_ids", "subnets", "managed_policy_arns",
    "inline_policies", "roles", "Statement", "Action", "NotAction", "Resource",
    "NotResource", "AWS", "Service", "Federated", "CanonicalUser", "records",
    "container_definitions", "environment", "secrets", "secretOptions", "portMappings",
    "mountPoints", "resourceRequirements", "dependsOn", "targets",
}


def _canonical(value: Any, field: str) -> Any:
    if isinstance(value, dict):
        return {key: _canonical(item, key) for key, item in sorted(value.items())}
    if isinstance(value, list):
        items = [_canonical(item, field) for item in value]
        return sorted(items, key=repr) if field in _UNORDERED_FIELDS else items
    return value
