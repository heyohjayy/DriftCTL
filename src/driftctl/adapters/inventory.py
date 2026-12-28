"""Validate the two inventory formats before adapters supply optional defaults."""

from typing import Any


# Some older snapshots have a name but no provider ID.
_IDENTIFIERS = {
    "SecurityGroups": ("GroupId", "GroupName"),
    "Buckets": ("Name",),
    "Vpcs": ("VpcId",),
    "Subnets": ("SubnetId",),
    "InternetGateways": ("InternetGatewayId",),
    "RouteTables": ("RouteTableId",),
    "NetworkAcls": ("NetworkAclId",),
    "NatGateways": ("NatGatewayId",),
    "IamRoles": ("RoleName",),
    "InstanceProfiles": ("InstanceProfileName",),
    "HostedZones": ("Id",),
    "LoadBalancers": ("LoadBalancerArn",),
    "TargetGroups": ("TargetGroupArn",),
    "DBInstances": ("DBInstanceIdentifier",),
    "ECSClusters": ("clusterName",),
    "ECSServices": ("serviceName",),
    "ECSTaskDefinitions": ("family", "taskDefinitionArn"),
    "ECSCapacityProviders": ("name",),
    "LogGroups": ("logGroupName",),
    "LambdaFunctions": ("FunctionName",),
    "EventBridgeRules": ("Name",),
    "EKSClusters": ("name",),
    "EKSNodegroups": ("nodegroupName",),
    "Reservations": ("Instances",),
    "CollectionDiagnostics": ("message",),
}
_CHILD_COLLECTIONS = {
    "RecordSets": ("Name", "Type"),
    "Listeners": ("ListenerArn",),
    "ListenerRules": ("RuleArn",),
}


def _objects(value: Any, field: str) -> list[dict]:
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise ValueError(f"Invalid {field}. Supply a list of objects.")
    return value


def terraform_root(payload: dict) -> dict:
    values = payload.get("values") if isinstance(payload, dict) else None
    root = values.get("root_module") if isinstance(values, dict) else None
    if not isinstance(root, dict) or "resources" in payload or "planned_values" in payload:
        raise ValueError("Invalid Terraform state. Use terraform show -json with values.root_module.")
    return root


def validate_module(module: dict) -> None:
    if set(module) - {"resources", "child_modules", "address"}:
        raise ValueError("Invalid Terraform module. Use resources and child_modules from terraform show -json.")
    _objects(module.get("child_modules", []), "Terraform child_modules")
    for item in _objects(module.get("resources", []), "Terraform resources"):
        if (item.get("mode") not in ("managed", "data", "ephemeral")
                or not isinstance(item.get("type"), str) or not item["type"]
                or not isinstance(item.get("values"), dict)):
            raise ValueError("Invalid Terraform resource. Supply its mode, type and values from terraform show -json.")


def validate_live_inventory(payload: dict) -> None:
    if not isinstance(payload, dict):
        raise ValueError("Invalid AWS inventory. Supply a JSON object.")
    for key, rows in payload.items():
        if key in _CHILD_COLLECTIONS or key == "TargetGroupReferences":
            if not isinstance(rows, dict):
                raise ValueError(f"Invalid AWS {key}. Supply an object keyed by parent ID.")
            if key in _CHILD_COLLECTIONS:
                for children in rows.values():
                    for child in _objects(children, f"AWS {key}"):
                        if not all(isinstance(child.get(k), str) and child[k] for k in _CHILD_COLLECTIONS[key]):
                            raise ValueError(f"Incomplete AWS {key} entry. Check the resource identifiers.")
            continue
        if key not in _IDENTIFIERS:
            raise ValueError(f"Unknown AWS inventory field {key!r}. Use the documented AWS inventory keys.")
        for item in _objects(rows, f"AWS {key}"):
            for field in ("Tags", "tags"):
                tags = item.get(field)
                if tags is not None and not isinstance(tags, dict):
                    _objects(tags, f"AWS {key}.{field}")
            if key == "Reservations":
                for instance in _objects(item.get("Instances"), "AWS Reservations.Instances"):
                    if not instance.get("InstanceId"):
                        raise ValueError("Missing AWS InstanceId in Reservations.Instances.")
            elif not any(isinstance(item.get(k), str) and item[k] for k in _IDENTIFIERS[key]):
                fields = " or ".join(_IDENTIFIERS[key])
                raise ValueError(f"Incomplete AWS {key} entry. Supply {fields}.")

    # Validate parent links after reading every collection, regardless of JSON key order.
    parents = {
        "RecordSets": {item["Id"] for item in payload.get("HostedZones", [])},
        "Listeners": {item["LoadBalancerArn"] for item in payload.get("LoadBalancers", [])},
        "ListenerRules": {item["ListenerArn"] for group in payload.get("Listeners", {}).values() for item in group},
    }
    for key, identifiers in parents.items():
        if any(children and parent not in identifiers for parent, children in payload.get(key, {}).items()):
            raise ValueError(f"Incomplete AWS {key}. Include the parent resource in the inventory.")
