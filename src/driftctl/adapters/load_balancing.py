"""Common scope for Application Load Balancer target groups."""


def is_application_target(protocol: str | None, parents: list[str] | None) -> bool:
    # Lambda target groups can omit the protocol. Keep unattached groups in scope.
    if protocol and protocol.upper() not in {"HTTP", "HTTPS"}:
        return False
    return not parents or any(
        ":loadbalancer/net/" not in arn and ":loadbalancer/gwy/" not in arn for arn in parents
    )


def ordered_actions(actions: list[dict]) -> list[dict]:
    """Use the service priority when provided, preserving sequence for equal priorities."""
    return sorted(actions, key=lambda action: action.get("order") or action.get("Order") or 0)
