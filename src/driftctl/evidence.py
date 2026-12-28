"""Keep sensitive values in memory when preparing a finding for output."""

from dataclasses import replace
from typing import Any

from driftctl.models import Finding, ResourceSnapshot

_PRIVATE_FIELDS = {"environment", "container_definitions", "targets"}
_NAMED_LISTS = {"container_definitions": "name", "targets": "id",
                "environment": "name", "secrets": "name", "secretOptions": "name"}


def _by_name(field: str, value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    indexed = {}
    for index, item in enumerate(value or []):
        name = item.get(_NAMED_LISTS[field]) or f"#{index + 1}"
        if name in indexed:
            # A duplicate name cannot identify which entry changed.
            return {f"#{i + 1}": entry for i, entry in enumerate(value)}
        indexed[name] = item
    return indexed


def _summary(field: str, expected: Any, live: Any) -> dict[str, Any]:
    """Describe changes by name. Never copy a payload or argument into the summary."""
    before, after = _by_name(field, expected), _by_name(field, live)
    changes = {}
    for name in sorted(before.keys() | after.keys()):
        if name in before and name in after and before[name] == after[name]:
            continue
        action = "added" if name not in before else "removed" if name not in after else "changed"
        if field in {"container_definitions", "targets"}:
            details = _summary("settings", before.get(name), after.get(name))
        elif field == "settings" and name in {"environment", "secrets", "logConfiguration", "secretOptions"}:
            details = _summary(name if name != "logConfiguration" else "settings",
                               before.get(name), after.get(name))
        else:
            details = None
        changes[name] = details or action
    return changes


def _safe_snapshot(snapshot: ResourceSnapshot | None, *, added: bool, modified: bool) -> ResourceSnapshot | None:
    if snapshot is None:
        return None
    attributes = snapshot.attributes.copy()
    for field in _PRIVATE_FIELDS.intersection(attributes):
        value = attributes.pop(field)
        if not modified:
            attributes[field] = _summary(field, None, value) if added else _summary(field, value, None)
    return replace(snapshot, attributes=attributes)


def evidence_finding(finding: Finding) -> Finding:
    """Remove private fields from both audit snapshots, even for unrelated changes."""
    changes = finding.changes.copy()
    for field in _PRIVATE_FIELDS.intersection(changes):
        values = changes[field]
        summary = _summary(field, values["expected"], values["live"])
        changes[field] = {"expected": "Values withheld", "live": summary or "changed"}
    modified = finding.expected is not None and finding.live is not None
    return replace(
        finding,
        expected=_safe_snapshot(finding.expected, added=False, modified=modified),
        live=_safe_snapshot(finding.live, added=True, modified=modified),
        changes=changes,
    )
