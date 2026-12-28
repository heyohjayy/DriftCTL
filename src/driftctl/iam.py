"""Shared IAM policy shapes for comparison and permission warnings."""

import json
from collections.abc import Iterator
from typing import Any


def _single(value: Any) -> Any:
    return value[0] if isinstance(value, list) and len(value) == 1 else value


def normalize_policy(document: Any) -> dict:
    if document is None:
        return {}
    if isinstance(document, str):
        try:
            document = json.loads(document)
        except json.JSONDecodeError as error:
            raise ValueError("Invalid IAM policy. Supply a JSON object.") from error
    if not isinstance(document, dict):
        raise ValueError("Invalid IAM policy. Supply a JSON object.")
    if "Statement" not in document:
        return document
    statements = document["Statement"]
    if isinstance(statements, dict):
        statements = [statements]
    if not isinstance(statements, list) or any(not isinstance(s, dict) for s in statements):
        raise ValueError("Invalid IAM Statement. Supply a statement or a list of statements.")

    normalized = []
    for original in statements:
        statement = original.copy()
        for key in ("Action", "NotAction", "Resource", "NotResource", "Principal", "NotPrincipal"):
            if key in statement:
                statement[key] = _single(statement[key])
        for key in ("Principal", "NotPrincipal"):
            if isinstance(statement.get(key), dict):
                statement[key] = {name: _single(value) for name, value in statement[key].items()}
        normalized.append(statement)
    return {**document, "Statement": normalized}


def _values(value: Any) -> list:
    return value if isinstance(value, list) else [value]


def admin_grants(policies: list[dict]) -> Iterator[dict]:
    for policy in policies:
        document = normalize_policy(policy.get("document"))
        for statement in document.get("Statement", []):
            if (statement.get("Effect") == "Allow"
                    and "*" in _values(statement.get("Action"))
                    and "*" in _values(statement.get("Resource"))):
                yield statement


def wildcard_trust_grants(policy: dict) -> Iterator[dict]:
    for statement in normalize_policy(policy).get("Statement", []):
        if statement.get("Effect") != "Allow":
            continue
        principal = statement.get("Principal")
        if isinstance(principal, dict):
            principal = principal.get("AWS")
        actions = _values(statement.get("Action"))
        if "*" in _values(principal) and any(
            str(action).lower() in {"sts:assumerole", "sts:*", "*"} for action in actions
        ):
            yield statement
