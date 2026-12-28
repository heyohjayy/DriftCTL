"""Shared Route 53 record identity and normalization."""


def record_id(zone_id: str | None, name: str, record_type: str, set_id: str | None) -> str | None:
    """Distinguish same-name zones and routing records with separate set identifiers."""
    if not zone_id:
        return None
    key = f"{zone_id.rsplit('/', 1)[-1]}|{name}|{record_type}"
    return f"{key}|{set_id}" if set_id else key


def alias_target(target: dict) -> list[dict]:
    if not target:
        return []
    return [{
        "name": (target.get("name") or target.get("DNSName") or "").lower().rstrip("."),
        "zone_id": (target.get("zone_id") or target.get("HostedZoneId") or "").rsplit("/", 1)[-1],
        "evaluate_target_health": bool(target.get("evaluate_target_health", target.get("EvaluateTargetHealth"))),
    }]
