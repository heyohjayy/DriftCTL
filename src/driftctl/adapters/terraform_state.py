"""Translate terraform show -json-style state into normalized snapshots."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterable

from driftctl.adapters.dns import alias_target, record_id
from driftctl.adapters.ecs import (
    assign_public_ip,
    auto_scaling_group_provider,
    capacity_provider_strategy,
    cluster_settings,
    container_definitions,
    custom_capacity_provider_strategy,
    custom_capacity_providers,
    launch_type,
    placement_constraints,
    placement_strategy,
    runtime_platform,
    task_definition_ref,
)
from driftctl.adapters.eks import cluster_configuration, node_group_configuration
from driftctl.adapters.inventory import terraform_root, validate_module
from driftctl.adapters.load_balancing import is_application_target, ordered_actions
from driftctl.adapters.network_acl import acl_entry
from driftctl.adapters.security_group_rules import canonicalize_security_group_rules
from driftctl.adapters.serverless import (
    eventbridge_rule_configuration,
    lambda_configuration,
)
from driftctl.adapters.storage import encryption_settings, public_access_block
from driftctl.iam import normalize_policy
from driftctl.models import CollectionDiagnostic, ResourceCategory, ResourceIdentity, ResourceSnapshot

_SUPPORTED = frozenset({
    "aws_security_group", "aws_vpc_security_group_ingress_rule", "aws_vpc_security_group_egress_rule",
    "aws_s3_bucket", "aws_s3_bucket_public_access_block", "aws_s3_bucket_server_side_encryption_configuration", "aws_instance",
    "aws_vpc", "aws_subnet", "aws_internet_gateway", "aws_route_table", "aws_route", "aws_route_table_association",
    "aws_network_acl", "aws_network_acl_rule", "aws_network_acl_association", "aws_iam_role", "aws_iam_role_policy_attachment",
    "aws_iam_role_policy", "aws_iam_instance_profile", "aws_route53_zone", "aws_route53_record", "aws_nat_gateway",
    "aws_lb", "aws_alb", "aws_lb_target_group", "aws_lb_listener", "aws_lb_listener_rule", "aws_db_instance",
    "aws_ecs_cluster", "aws_ecs_cluster_capacity_providers", "aws_ecs_capacity_provider",
    "aws_ecs_task_definition", "aws_ecs_service", "aws_cloudwatch_log_group",
    "aws_lambda_function", "aws_cloudwatch_event_rule", "aws_cloudwatch_event_target",
    "aws_eks_cluster", "aws_eks_node_group",
})


@dataclass(frozen=True)
class TerraformStateAdaptation:
    snapshots: list[ResourceSnapshot]
    diagnostics: tuple[CollectionDiagnostic, ...]

    def require_complete(self) -> None:
        incomplete = [f"{d.resource_address}: {d.message}" for d in self.diagnostics if d.incomplete]
        if incomplete:
            raise ValueError("Incomplete Terraform inventory. " + " ".join(incomplete))


def adapt_terraform_state(payload: dict[str, Any]) -> list[ResourceSnapshot]:
    adaptation = adapt_terraform_state_with_diagnostics(payload)
    adaptation.require_complete()
    return adaptation.snapshots


def adapt_terraform_state_with_diagnostics(payload: dict[str, Any]) -> TerraformStateAdaptation:
    resources = list(_walk(terraform_root(payload)))
    diagnostics = [CollectionDiagnostic("terraform_state", f"Skipped unsupported Terraform resource type: {r.get('type') or 'unknown'}.", r.get("address")) for r in resources if r.get("mode") == "managed" and r.get("type") not in _SUPPORTED]
    companions, child_diagnostics = _companions(resources)
    diagnostics.extend(child_diagnostics)
    zones = {v.get("zone_id") or v.get("id"): _zone_name(v) for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_route53_zone" if (v := r.get("values", {}))}
    zone_tags = {v.get("zone_id") or v.get("id"): v.get("tags", {}) for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_route53_zone" if (v := r.get("values", {}))}
    subnets = {v.get("id"): v.get("vpc_id") for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_subnet" if (v := r.get("values", {}))}
    load_balancers = {v.get("arn"): _named(v, r) for r in resources if r.get("mode") == "managed" and r.get("type") in {"aws_lb", "aws_alb"} and _is_application_lb(v := r.get("values", {}))}
    load_balancer_tags = {v.get("arn"): v.get("tags", {}) for r in resources if r.get("mode") == "managed" and r.get("type") in {"aws_lb", "aws_alb"} and _is_application_lb(v := r.get("values", {}))}
    target_groups = {v.get("arn"): _named(v, r) for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_lb_target_group" if (v := r.get("values", {}))}
    listeners = {
        v.get("arn"): _listener_name(v, load_balancers) for r in resources
        if r.get("mode") == "managed" and r.get("type") == "aws_lb_listener"
        if (v := r["values"]).get("load_balancer_arn") in load_balancers
    }
    listener_tags = {v.get("arn"): load_balancer_tags.get(v.get("load_balancer_arn"), {}) for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_lb_listener" if (v := r.get("values", {}))}
    eks_tags = {
        r["values"].get("name") or r["name"]: r["values"]["tags"]
        for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_eks_cluster"
    }
    ecs_clusters, ecs_cluster_tags = _ecs_cluster_maps(resources)
    ecs_cluster_capacity, ecs_capacity_diagnostics = _ecs_cluster_capacity_config(resources, ecs_clusters)
    diagnostics.extend(ecs_capacity_diagnostics)
    ecs_task_tags = _ecs_task_definition_tags(resources, ecs_cluster_tags)
    eventbridge_targets, eventbridge_diagnostics = _eventbridge_targets_by_rule(resources)
    diagnostics.extend(eventbridge_diagnostics)
    snapshots: list[ResourceSnapshot] = []
    for resource in resources:
        if resource.get("mode") != "managed":
            continue
        kind, values = resource.get("type"), resource.get("values", {})
        if kind == "aws_security_group": snapshots.append(_security_group(resource, values, companions["sg"].get(values.get("id"), {})))
        elif kind == "aws_s3_bucket": snapshots.append(_s3(resource, values, companions["bucket"].get(values.get("bucket") or values.get("id"), {})))
        elif kind == "aws_instance": snapshots.append(_instance(resource, values))
        elif kind == "aws_vpc": snapshots.append(_network(resource, values, "vpc", {"cidr_block": values.get("cidr_block"), "tags": values.get("tags", {})}))
        elif kind == "aws_subnet": snapshots.append(_network(resource, values, "subnet", {"vpc_id": values.get("vpc_id"), "cidr_block": values.get("cidr_block"), "availability_zone": values.get("availability_zone"), "map_public_ip_on_launch": bool(values.get("map_public_ip_on_launch")), "tags": values.get("tags", {})}))
        elif kind == "aws_internet_gateway": snapshots.append(_network(resource, values, "internet_gateway", {"vpc_id": values.get("vpc_id"), "tags": values.get("tags", {})}))
        elif kind == "aws_route_table": snapshots.append(_route_table(resource, values, companions["rt"].get(values.get("id"), {})))
        elif kind == "aws_network_acl": snapshots.append(_nacl(resource, values, companions["acl"].get(values.get("id"), {})))
        elif kind == "aws_iam_role": snapshots.append(_role(resource, values, companions["role"].get(values.get("name"), {})))
        elif kind == "aws_iam_instance_profile": snapshots.append(_profile(resource, values))
        elif kind == "aws_route53_zone": snapshots.append(_zone(resource, values))
        elif kind == "aws_nat_gateway": snapshots.append(_nat_gateway(resource, values, subnets))
        elif kind in {"aws_lb", "aws_alb"}:
            if _is_application_lb(values): snapshots.append(_load_balancer(resource, values))
            else: diagnostics.append(CollectionDiagnostic("terraform_state", "Skipped non-Application Load Balancer resource.", resource.get("address")))
        elif kind == "aws_lb_target_group":
            if is_application_target(values.get("protocol"), values.get("load_balancer_arns")):
                snapshots.append(_target_group(resource, values))
            else:
                diagnostics.append(CollectionDiagnostic("terraform_state", "Skipped non-Application Load Balancer target group.", resource.get("address")))
        elif kind == "aws_lb_listener":
            if values.get("load_balancer_arn") in load_balancers:
                snapshots.append(_listener(resource, values, load_balancers, load_balancer_tags, target_groups))
            else:
                diagnostics.append(CollectionDiagnostic("terraform_state", "Skipped listener without a supported load balancer in this state.", resource.get("address")))
        elif kind == "aws_lb_listener_rule":
            listener = listeners.get(values.get("listener_arn"))
            if listener: snapshots.append(_listener_rule(resource, values, listener, listener_tags.get(values.get("listener_arn"), {}), target_groups))
            else: diagnostics.append(CollectionDiagnostic("terraform_state", "Skipped listener rule because its parent listener is not supported in this state.", resource.get("address")))
        elif kind == "aws_db_instance": snapshots.append(_db_instance(resource, values))
        elif kind == "aws_ecs_cluster":
            cluster_name = values.get("name") or resource["name"]
            snapshots.append(_ecs_cluster(resource, values, ecs_cluster_capacity.get(cluster_name, {})))
        elif kind == "aws_ecs_capacity_provider": snapshots.append(_ecs_capacity_provider(resource, values))
        elif kind == "aws_ecs_task_definition": snapshots.append(_ecs_task_definition(resource, values, ecs_task_tags))
        elif kind == "aws_ecs_service": snapshots.append(_ecs_service(resource, values, ecs_clusters, ecs_cluster_tags, target_groups))
        elif kind == "aws_cloudwatch_log_group": snapshots.append(_log_group(resource, values))
        elif kind == "aws_lambda_function": snapshots.append(_lambda_function(resource, values))
        elif kind == "aws_eks_cluster": snapshots.append(_eks_cluster(resource, values))
        elif kind == "aws_eks_node_group": snapshots.append(_eks_node_group(resource, values, eks_tags))
        elif kind == "aws_cloudwatch_event_rule":
            if values.get("schedule_expression"):
                key = (
                    values.get("event_bus_name") or "default",
                    values.get("name") or resource["name"],
                )
                snapshots.append(
                    _eventbridge_rule(resource, values, eventbridge_targets.get(key, []))
                )
            else:
                diagnostics.append(CollectionDiagnostic(
                    "terraform_state",
                    "Skipped EventBridge rule because only scheduled rules are supported.",
                    resource.get("address"),
                ))
        elif kind == "aws_route53_record":
            zone_id = values.get("zone_id")
            if zone_id not in zones: diagnostics.append(CollectionDiagnostic("terraform_state", "Skipped Route 53 record because its parent hosted zone is not supported in this state.", resource.get("address")))
            else: snapshots.append(_record(resource, values, zones[zone_id], zone_tags[zone_id]))
    return TerraformStateAdaptation(snapshots, tuple(diagnostics))


def _eventbridge_targets_by_rule(
    resources: list[dict[str, Any]],
) -> tuple[dict[tuple[str, str], list[dict[str, Any]]], list[CollectionDiagnostic]]:
    parents: dict[tuple[str, str], tuple[str, str]] = {}
    targets: dict[tuple[str, str], list[dict[str, Any]]] = {}
    diagnostics: list[CollectionDiagnostic] = []
    for resource in resources:
        if resource.get("mode") != "managed" or resource.get("type") != "aws_cloudwatch_event_rule":
            continue
        values = resource.get("values", {})
        if not values.get("schedule_expression"):
            continue
        bus = values.get("event_bus_name") or "default"
        name = values.get("name") or resource["name"]
        key = (bus, name)
        for reference in (name, values.get("arn"), values.get("id")):
            if reference:
                parents[(bus, str(reference))] = key
    for resource in resources:
        if resource.get("mode") != "managed" or resource.get("type") != "aws_cloudwatch_event_target":
            continue
        values = resource.get("values", {})
        bus = values.get("event_bus_name") or "default"
        parent = parents.get((bus, str(values.get("rule") or "")))
        if not parent:
            diagnostics.append(CollectionDiagnostic(
                "terraform_state",
                "Skipped EventBridge target because its parent is not a supported scheduled rule.",
                resource.get("address"),
            ))
            continue
        targets.setdefault(parent, []).append(values)
    return targets, diagnostics


def _walk(module: dict[str, Any]) -> Iterable[dict[str, Any]]:
    validate_module(module)
    for resource in module.get("resources", []):
        values = resource.get("values") or {}
        # tags_all includes provider defaults. Keep the original state untouched.
        tags = values.get("tags_all") or values.get("tags") or {}
        yield {**resource, "values": {**values, "tags": tags}}
    for child in module.get("child_modules", []): yield from _walk(child)


def _companions(resources: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[CollectionDiagnostic]]:
    out = {"bucket": {}, "sg": {}, "rt": {}, "acl": {}, "role": {}}
    diagnostics: list[CollectionDiagnostic] = []
    parents = {
        "bucket": {
            r["values"].get("bucket") or r["values"].get("id")
            for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_s3_bucket"
        },
        "sg": {r.get("values", {}).get("id") for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_security_group"},
        "rt": {r.get("values", {}).get("id") for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_route_table"},
        "acl": {r.get("values", {}).get("id") for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_network_acl"},
        "role": {r.get("values", {}).get("name") for r in resources if r.get("mode") == "managed" and r.get("type") == "aws_iam_role"},
    }
    for r in resources:
        if r.get("mode") != "managed": continue
        kind, v = r.get("type"), r.get("values", {})
        if kind in {"aws_s3_bucket_public_access_block", "aws_s3_bucket_server_side_encryption_configuration"}:
            if not v.get("bucket") or v["bucket"] not in parents["bucket"]:
                diagnostics.append(CollectionDiagnostic(
                    "terraform_state", "Skipped S3 settings because the parent bucket is missing from this state.",
                    r.get("address") or kind, incomplete=True,
                ))
                continue
        if kind == "aws_s3_bucket_public_access_block":
            out["bucket"].setdefault(v["bucket"], {})["public_access_block"] = public_access_block(v)
        elif kind == "aws_s3_bucket_server_side_encryption_configuration":
            rule = _first(v.get("rule"))
            settings = _first(rule.get("apply_server_side_encryption_by_default"))
            out["bucket"].setdefault(v["bucket"], {})["encryption"] = encryption_settings(settings)
        elif kind in {"aws_vpc_security_group_ingress_rule", "aws_vpc_security_group_egress_rule"}:
            _attach(out["sg"], parents["sg"], v.get("security_group_id"), "ingress" if kind.endswith("ingress_rule") else "egress", _sg_rule(v), diagnostics, r, "security-group rule")
        elif kind in {"aws_route", "aws_route_table_association"}:
            pid = v.get("route_table_id"); child = "routes" if kind == "aws_route" else "associations"; value = _route(v) if kind == "aws_route" else {"subnet_id": v.get("subnet_id")}
            _attach(out["rt"], parents["rt"], pid, child, value, diagnostics, r, "route-table child")
        elif kind in {"aws_network_acl_rule", "aws_network_acl_association"}:
            pid = v.get("network_acl_id"); child = "entries" if kind == "aws_network_acl_rule" else "associations"; value = acl_entry(v) if kind == "aws_network_acl_rule" else {"subnet_id": v.get("subnet_id")}
            _attach(out["acl"], parents["acl"], pid, child, value, diagnostics, r, "network-ACL child")
        elif kind in {"aws_iam_role_policy_attachment", "aws_iam_role_policy"}:
            role = v.get("role")
            if role not in parents["role"]: diagnostics.append(CollectionDiagnostic("terraform_state", "Skipped IAM role policy child because its parent role is not supported in this state.", r.get("address"))); continue
            parent = out["role"].setdefault(role, {"managed": [], "inline": []})
            (parent["managed"] if kind.endswith("attachment") else parent["inline"]).append(v.get("policy_arn") if kind.endswith("attachment") else {"name": v.get("name"), "document": normalize_policy(v.get("policy"))})
    return out, diagnostics


def _attach(store: dict[str, Any], parents: set[Any], parent: Any, child: str, value: Any, diagnostics: list[CollectionDiagnostic], resource: dict[str, Any], label: str) -> None:
    if parent not in parents: diagnostics.append(CollectionDiagnostic("terraform_state", f"Skipped {label} because its parent is not supported in this state.", resource.get("address"))); return
    store.setdefault(parent, {}).setdefault(child, []).append(value)


def _security_group(r: dict[str, Any], v: dict[str, Any], c: dict[str, Any]) -> ResourceSnapshot:
    ingress = [_sg_rule(x, v.get("id")) for x in v.get("ingress") or []] + c.get("ingress", [])
    egress = [_sg_rule(x, v.get("id")) for x in v.get("egress") or []] + c.get("egress", [])
    return ResourceSnapshot(ResourceIdentity("aws", "security_group", v.get("name") or v.get("group_name") or v.get("id") or r["name"], v.get("id")), ResourceCategory.NETWORKING, {"vpc_id": v.get("vpc_id"), "ingress": canonicalize_security_group_rules(ingress), "egress": canonicalize_security_group_rules(egress), "tags": v.get("tags", {})}, r.get("address"))


def _sg_rule(v: dict[str, Any], group_id: str | None = None) -> dict[str, Any]:
    groups = list(v.get("security_groups") or [])
    if v.get("referenced_security_group_id"):
        groups.append(v["referenced_security_group_id"])
    if group_id and v.get("self"):
        groups.append(group_id)
    return {
        "from_port": v.get("from_port"), "to_port": v.get("to_port"),
        "protocol": v.get("ip_protocol", v.get("protocol")),
        "cidr_blocks": sorted((v.get("cidr_blocks") or []) + ([v["cidr_ipv4"]] if v.get("cidr_ipv4") else [])),
        "ipv6_cidr_blocks": sorted((v.get("ipv6_cidr_blocks") or []) + ([v["cidr_ipv6"]] if v.get("cidr_ipv6") else [])),
        "prefix_list_ids": sorted((v.get("prefix_list_ids") or []) + ([v["prefix_list_id"]] if v.get("prefix_list_id") else [])),
        "security_group_ids": sorted(groups),
    }


def _network(r: dict[str, Any], v: dict[str, Any], kind: str, attrs: dict[str, Any]) -> ResourceSnapshot: return ResourceSnapshot(ResourceIdentity("aws", kind, v.get("tags", {}).get("Name") or v.get("id") or r["name"], v.get("id")), ResourceCategory.NETWORKING, attrs, r.get("address"))

def _route_table(r: dict[str, Any], v: dict[str, Any], c: dict[str, Any]) -> ResourceSnapshot:
    routes = [_route(x) for x in v.get("route", [])] + c.get("routes", []); routes = _deduplicate([route for route in routes if route.get("target") != "local"]); return _network(r, v, "route_table", {"vpc_id": v.get("vpc_id"), "routes": sorted(routes, key=repr), "associations": sorted(c.get("associations", []), key=repr), "tags": v.get("tags", {})})

def _route(v: dict[str, Any]) -> dict[str, Any]:
    targets = ("gateway_id", "nat_gateway_id", "transit_gateway_id",
               "vpc_peering_connection_id", "network_interface_id", "instance_id")
    target = next((v[k] for k in targets if v.get(k)), None)
    return {
        "destination_ipv4": _none_if_blank(v.get("destination_cidr_block") or v.get("cidr_block")),
        "destination_ipv6": _none_if_blank(v.get("destination_ipv6_cidr_block") or v.get("ipv6_cidr_block")),
        "target": target,
        "target_type": "internet_gateway" if target and str(target).startswith("igw-") else None,
    }


def _nacl(r: dict[str, Any], v: dict[str, Any], c: dict[str, Any]) -> ResourceSnapshot:
    entries = [acl_entry(x) for x in v.get("ingress") or []]
    entries += [acl_entry({**x, "egress": True}) for x in v.get("egress") or []]
    entries += c.get("entries", [])
    associations = [{"subnet_id": sid} for sid in v.get("subnet_ids") or []]
    associations += c.get("associations", [])
    return _network(r, v, "network_acl", {
        "vpc_id": v.get("vpc_id"), "entries": sorted(_deduplicate(entries), key=repr),
        "associations": sorted(_deduplicate(associations), key=repr), "tags": v.get("tags", {}),
    })


def _role(r: dict[str, Any], v: dict[str, Any], c: dict[str, Any]) -> ResourceSnapshot:
    inline = [
        {"name": x.get("name"), "document": normalize_policy(x.get("policy"))}
        for x in v.get("inline_policy", [])
    ] + c.get("inline", [])
    return ResourceSnapshot(
        ResourceIdentity("aws", "iam_role", v.get("name") or r["name"], v.get("unique_id")),
        ResourceCategory.IAM,
        {
            "trust_policy": normalize_policy(v.get("assume_role_policy")),
            "managed_policy_arns": sorted(set(
                (v.get("managed_policy_arns") or [])
                + [x for x in c.get("managed", []) if x]
            )),
            "inline_policies": sorted(_deduplicate(inline), key=repr),
            "tags": v.get("tags", {}),
        },
        r.get("address"),
    )

def _profile(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot: return ResourceSnapshot(ResourceIdentity("aws", "iam_instance_profile", v.get("name") or r["name"], v.get("unique_id")), ResourceCategory.IAM, {"roles": sorted([v["role"]] if v.get("role") else v.get("roles", [])), "tags": v.get("tags", {})}, r.get("address"))
def _zone(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot: return ResourceSnapshot(ResourceIdentity("aws", "route53_hosted_zone", _zone_name(v), v.get("zone_id") or v.get("id")), ResourceCategory.OTHER, {"private_zone": bool(v.get("private_zone")) or bool(v.get("vpc")), "tags": v.get("tags", {})}, r.get("address"))
def _record(r: dict[str, Any], v: dict[str, Any], zone: str, tags: dict[str, str]) -> ResourceSnapshot:
    name, typ = str(v.get("name", "")).rstrip("."), v.get("type")
    alias = alias_target(_first(v.get("alias")))
    identity = record_id(v.get("zone_id"), name, typ, v.get("set_identifier"))
    return ResourceSnapshot(
        ResourceIdentity("aws", "route53_record", f"{zone}|{name}|{typ}", identity),
        ResourceCategory.OTHER,
        {"zone": zone, "name": name, "type": typ, "ttl": None if alias else v.get("ttl"),
         "records": sorted(v.get("records") or []), "alias": alias, "tags": tags},
        r.get("address"),
    )

def _zone_name(v: dict[str, Any]) -> str: return str(v.get("name") or v.get("id") or "").rstrip(".")
def _none_if_blank(value: Any) -> Any: return None if value in (None, "") else value
def _s3(r: dict[str, Any], v: dict[str, Any], c: dict[str, Any]) -> ResourceSnapshot:
    name = v.get("bucket") or v.get("id") or r["name"]
    return ResourceSnapshot(
        ResourceIdentity("aws", "s3_bucket", name), ResourceCategory.STORAGE,
        {"bucket": name, "tags": v.get("tags", {}),
         "public_access_block": c.get("public_access_block") or public_access_block({}),
         "encryption": c.get("encryption", {})},
        r.get("address"),
    )


def _instance(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot: return ResourceSnapshot(ResourceIdentity("aws", "instance", v.get("tags", {}).get("Name") or v.get("id") or r["name"], v.get("id")), ResourceCategory.COMPUTE, {"instance_type": v.get("instance_type"), "ami": v.get("ami"), "subnet_id": v.get("subnet_id"), "associate_public_ip_address": bool(v.get("associate_public_ip_address")), "security_group_ids": sorted(v.get("vpc_security_group_ids", [])), "tags": v.get("tags", {})}, r.get("address"))


def _ecs_cluster_maps(resources: list[dict[str, Any]]) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    names: dict[str, str] = {}
    tags: dict[str, dict[str, str]] = {}
    for resource in resources:
        if resource.get("mode") != "managed" or resource.get("type") != "aws_ecs_cluster":
            continue
        values = resource.get("values", {})
        name = values.get("name") or resource.get("name")
        for reference in (values.get("arn"), values.get("id"), name):
            if reference:
                names[str(reference)] = name
                tags[str(reference)] = values.get("tags", {})
    return names, tags


def _ecs_cluster_capacity_config(
    resources: list[dict[str, Any]],
    clusters: dict[str, str],
) -> tuple[dict[str, dict[str, Any]], list[CollectionDiagnostic]]:
    values_by_cluster: dict[str, dict[str, Any]] = {}
    diagnostics: list[CollectionDiagnostic] = []
    for resource in resources:
        if resource.get("mode") != "managed" or resource.get("type") != "aws_ecs_cluster_capacity_providers":
            continue
        values = resource.get("values", {})
        cluster_ref = str(values.get("cluster_name") or "")
        cluster_name = clusters.get(cluster_ref)
        if not cluster_name:
            diagnostics.append(CollectionDiagnostic(
                "terraform_state",
                "Skipped ECS cluster capacity-provider configuration because its parent cluster is not supported in this state.",
                resource.get("address"),
            ))
            continue
        values_by_cluster[cluster_name] = {
            "capacity_providers": custom_capacity_providers(values.get("capacity_providers")),
            "default_capacity_provider_strategy": custom_capacity_provider_strategy(
                values.get("default_capacity_provider_strategy")
            ),
        }
    return values_by_cluster, diagnostics


def _ecs_cluster(r: dict[str, Any], v: dict[str, Any], capacity: dict[str, Any]) -> ResourceSnapshot:
    name = v.get("name") or r["name"]
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_cluster", name),
        ResourceCategory.COMPUTE,
        {
            "settings": cluster_settings(v.get("setting")),
            "capacity_providers": capacity.get("capacity_providers", []),
            "default_capacity_provider_strategy": capacity.get("default_capacity_provider_strategy", []),
            "tags": v.get("tags", {}),
        },
        r.get("address"),
    )


def _ecs_capacity_provider(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot:
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_capacity_provider", v.get("name") or r["name"]),
        ResourceCategory.COMPUTE,
        {
            "auto_scaling_group_provider": auto_scaling_group_provider(v.get("auto_scaling_group_provider")),
            "tags": v.get("tags", {}),
        },
        r.get("address"),
    )


def _ecs_task_definition_tags(resources: list[dict[str, Any]], cluster_tags: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    tags: dict[str, dict[str, str]] = {}
    for resource in resources:
        if resource.get("mode") != "managed" or resource.get("type") != "aws_ecs_service":
            continue
        values = resource.get("values", {})
        reference = task_definition_ref(values.get("task_definition"))
        if reference:
            cluster_ref = str(values.get("cluster") or "default")
            tags[reference] = values.get("tags", {}) or cluster_tags.get(cluster_ref, {})
    return tags


def _ecs_task_definition(r: dict[str, Any], v: dict[str, Any], inherited_tags: dict[str, dict[str, str]]) -> ResourceSnapshot:
    identity = task_definition_ref(v.get("arn")) or f"{v.get('family') or r['name']}:{v.get('revision')}"
    ephemeral = _first(v.get("ephemeral_storage"))
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_task_definition", identity),
        ResourceCategory.COMPUTE,
        {
            "family": v.get("family") or r["name"],
            "revision": v.get("revision"),
            "network_mode": v.get("network_mode"),
            "requires_compatibilities": sorted(v.get("requires_compatibilities", [])),
            "cpu": _string_or_none(v.get("cpu")),
            "memory": _string_or_none(v.get("memory")),
            "execution_role_arn": v.get("execution_role_arn"),
            "task_role_arn": v.get("task_role_arn"),
            "runtime_platform": runtime_platform(v.get("runtime_platform")),
            "ephemeral_storage_gib": ephemeral.get("size_in_gib"),
            "ipc_mode": v.get("ipc_mode"),
            "pid_mode": v.get("pid_mode"),
            "placement_constraints": placement_constraints(v.get("placement_constraints")),
            "container_definitions": container_definitions(v.get("container_definitions")),
            "tags": v.get("tags", {}) or inherited_tags.get(identity, {}),
        },
        r.get("address"),
    )


def _ecs_service(
    r: dict[str, Any],
    v: dict[str, Any],
    clusters: dict[str, str],
    cluster_tags: dict[str, dict[str, str]],
    target_groups: dict[str, str],
) -> ResourceSnapshot:
    cluster_ref = str(v.get("cluster") or "default")
    cluster = clusters.get(cluster_ref, cluster_ref.rsplit("/", 1)[-1])
    network = _first(v.get("network_configuration"))
    deployment = _first(v.get("deployment_circuit_breaker"))
    tags = v.get("tags", {}) or cluster_tags.get(cluster_ref, {})
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_service", f"{cluster}|{v.get('name') or r['name']}"),
        ResourceCategory.COMPUTE,
        {
            "cluster": cluster,
            "task_definition": task_definition_ref(v.get("task_definition")),
            "desired_count": v.get("desired_count"),
            "launch_type": launch_type(v.get("launch_type")),
            "capacity_provider_strategy": capacity_provider_strategy(v.get("capacity_provider_strategy")),
            "placement_constraints": placement_constraints(v.get("placement_constraints")),
            "placement_strategy": placement_strategy(v.get("ordered_placement_strategy")),
            "network_configuration": {
                "subnets": sorted(network.get("subnets", [])),
                "security_groups": sorted(network.get("security_groups", [])),
                "assign_public_ip": assign_public_ip(network.get("assign_public_ip")),
            },
            "deployment": {
                "minimum_healthy_percent": v.get("deployment_minimum_healthy_percent", 100),
                "maximum_percent": v.get("deployment_maximum_percent", 200),
                "circuit_breaker_enable": deployment.get("enable", False),
                "circuit_breaker_rollback": deployment.get("rollback", False),
            },
            "scheduling_strategy": v.get("scheduling_strategy") or "REPLICA",
            "enable_execute_command": bool(v.get("enable_execute_command")),
            "load_balancers": _ecs_load_balancers(v.get("load_balancer", []), target_groups),
            "tags": tags,
        },
        r.get("address"),
    )


def _ecs_load_balancers(values: list[dict[str, Any]], target_groups: dict[str, str]) -> list[dict[str, Any]]:
    return sorted(
        ({
            "target_group": target_groups.get(item.get("target_group_arn"), item.get("target_group_arn")),
            "container_name": item.get("container_name"),
            "container_port": item.get("container_port"),
        } for item in values),
        key=repr,
    )


def _log_group(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot:
    return ResourceSnapshot(
        ResourceIdentity("aws", "cloudwatch_log_group", v.get("name") or r["name"]),
        ResourceCategory.OTHER,
        {
            "retention_in_days": v.get("retention_in_days") or None,
            "kms_key_id": _none_if_blank(v.get("kms_key_id")),
            "log_group_class": v.get("log_group_class") or "STANDARD",
            "tags": v.get("tags", {}),
        },
        r.get("address"),
    )


def _lambda_function(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot:
    attributes = lambda_configuration(v)
    attributes["tags"] = v.get("tags", {})
    return ResourceSnapshot(
        ResourceIdentity("aws", "lambda_function", v.get("function_name") or r["name"]),
        ResourceCategory.COMPUTE,
        attributes,
        r.get("address"),
    )


def _eventbridge_rule(
    r: dict[str, Any],
    v: dict[str, Any],
    targets: list[dict[str, Any]],
) -> ResourceSnapshot:
    attributes = eventbridge_rule_configuration(v, targets)
    attributes["tags"] = v.get("tags", {})
    return ResourceSnapshot(
        ResourceIdentity(
            "aws",
            "eventbridge_scheduled_rule",
            v.get("name") or r["name"],
        ),
        ResourceCategory.OTHER,
        attributes,
        r.get("address"),
    )


def _eks_cluster(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot:
    attributes = cluster_configuration(v)
    attributes["tags"] = v.get("tags", {})
    return ResourceSnapshot(
        ResourceIdentity("aws", "eks_cluster", v.get("name") or r["name"]),
        ResourceCategory.COMPUTE,
        attributes,
        r.get("address"),
    )


def _eks_node_group(r: dict[str, Any], v: dict[str, Any], cluster_tags: dict[str, dict[str, str]]) -> ResourceSnapshot:
    cluster = v.get("cluster_name") or "unknown"
    name = v.get("node_group_name") or r["name"]
    attributes = node_group_configuration(v)
    attributes["tags"] = v.get("tags", {})
    return ResourceSnapshot(
        ResourceIdentity("aws", "eks_managed_node_group", f"{cluster}|{name}"),
        ResourceCategory.COMPUTE,
        attributes,
        r.get("address"),
        scope_tags=attributes["tags"] or cluster_tags.get(cluster),
    )


def _first(value: Any) -> dict[str, Any]:
    if isinstance(value, list): return value[0] if value else {}
    return value if isinstance(value, dict) else {}


def _string_or_none(value: Any) -> str | None:
    return None if value in (None, "") else str(value)


def _named(v: dict[str, Any], r: dict[str, Any]) -> str: return v.get("tags", {}).get("Name") or v.get("name") or v.get("id") or r["name"]
def _is_application_lb(v: dict[str, Any]) -> bool: return v.get("load_balancer_type", "application") == "application"
def _nat_gateway(r: dict[str, Any], v: dict[str, Any], subnets: dict[str, Any]) -> ResourceSnapshot:
    subnet = v.get("subnet_id"); return ResourceSnapshot(ResourceIdentity("aws", "nat_gateway", _named(v, r), v.get("id")), ResourceCategory.NETWORKING, {"subnet_id": subnet, "vpc_id": v.get("vpc_id") or subnets.get(subnet), "allocation_ids": sorted([v["allocation_id"]] if v.get("allocation_id") else []), "connectivity_type": v.get("connectivity_type") or "public", "state": v.get("state") or "available", "tags": v.get("tags", {})}, r.get("address"))
def _load_balancer(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot:
    subnet_ids = list(v.get("subnets", [])) + [item.get("subnet_id") for item in v.get("subnet_mapping", []) if item.get("subnet_id")]
    return ResourceSnapshot(ResourceIdentity("aws", "application_load_balancer", _named(v, r), v.get("arn")), ResourceCategory.NETWORKING, {"scheme": v.get("internal") and "internal" or "internet-facing", "ip_address_type": v.get("ip_address_type") or "ipv4", "subnet_ids": sorted(set(subnet_ids)), "security_group_ids": sorted(v.get("security_groups", [])), "tags": v.get("tags", {})}, r.get("address"))
def _target_group(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot:
    health = v.get("health_check", [{}]); health = health[0] if isinstance(health, list) and health else {}; return ResourceSnapshot(ResourceIdentity("aws", "target_group", _named(v, r), v.get("arn")), ResourceCategory.NETWORKING, {"vpc_id": v.get("vpc_id"), "protocol": v.get("protocol"), "port": v.get("port"), "target_type": v.get("target_type") or "instance", "health_check": _health_check(health), "tags": v.get("tags", {})}, r.get("address"))
def _listener_name(v: dict[str, Any], load_balancers: dict[str, str]) -> str:
    return f"{load_balancers.get(v.get('load_balancer_arn'), v.get('load_balancer_arn', 'unknown'))}|{v.get('protocol')}|{v.get('port')}"
def _listener(r: dict[str, Any], v: dict[str, Any], load_balancers: dict[str, str], load_balancer_tags: dict[str, dict[str, str]], target_groups: dict[str, str]) -> ResourceSnapshot:
    lb_arn = v.get("load_balancer_arn"); lb_name = load_balancers.get(lb_arn, lb_arn or "unknown"); return ResourceSnapshot(ResourceIdentity("aws", "load_balancer_listener", f"{lb_name}|{v.get('protocol')}|{v.get('port')}", v.get("arn")), ResourceCategory.NETWORKING, {"load_balancer": lb_name, "protocol": v.get("protocol"), "port": v.get("port"), "ssl_policy": _none_if_blank(v.get("ssl_policy")), "certificate_arn": _none_if_blank(v.get("certificate_arn")), "default_actions": _actions(v.get("default_action", []), target_groups), "tags": v.get("tags", {}) or load_balancer_tags.get(lb_arn, {})}, r.get("address"))
def _listener_rule(r: dict[str, Any], v: dict[str, Any], listener: str, inherited_tags: dict[str, str], target_groups: dict[str, str]) -> ResourceSnapshot:
    return ResourceSnapshot(ResourceIdentity("aws", "load_balancer_listener_rule", f"{listener}|{v.get('priority')}", v.get("arn")), ResourceCategory.NETWORKING, {"listener": listener, "priority": str(v.get("priority")), "conditions": _conditions(v.get("condition", [])), "actions": _actions(v.get("action", []), target_groups), "tags": v.get("tags", {}) or inherited_tags}, r.get("address"))
def _db_instance(r: dict[str, Any], v: dict[str, Any]) -> ResourceSnapshot:
    identifier = v.get("identifier") or v.get("id") or r["name"]
    name = v.get("tags", {}).get("Name") or identifier
    return ResourceSnapshot(
        ResourceIdentity("aws", "rds_db_instance", name, v.get("resource_id") or v.get("id")),
        ResourceCategory.DATABASE,
        {
            "identifier": identifier,
            "engine": v.get("engine"),
            "engine_version": v.get("engine_version"),
            "instance_class": v.get("instance_class"),
            "allocated_storage": v.get("allocated_storage"),
            "storage_type": v.get("storage_type"),
            "storage_encrypted": bool(v.get("storage_encrypted")),
            "publicly_accessible": bool(v.get("publicly_accessible")),
            "vpc_security_group_ids": sorted(v.get("vpc_security_group_ids", [])),
            "db_subnet_group_name": v.get("db_subnet_group_name"),
            "backup_retention_period": v.get("backup_retention_period"),
            "deletion_protection": bool(v.get("deletion_protection")),
            "multi_az": bool(v.get("multi_az")),
            "port": v.get("port"),
            "copy_tags_to_snapshot": bool(v.get("copy_tags_to_snapshot")),
            "tags": v.get("tags", {}),
        },
        r.get("address"),
    )


def _health_check(v: dict[str, Any]) -> dict[str, Any]: return {"enabled": bool(v.get("enabled", True)), "protocol": v.get("protocol"), "port": v.get("port"), "path": v.get("path"), "interval": v.get("interval"), "timeout": v.get("timeout"), "healthy_threshold": v.get("healthy_threshold"), "unhealthy_threshold": v.get("unhealthy_threshold"), "matcher": v.get("matcher")}
def _actions(actions: list[dict[str, Any]], target_groups: dict[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "type": action.get("type"),
            "target_groups": _forward_tf(action, target_groups),
            "redirect": _redirect_tf(action.get("redirect")),
            "fixed_response": _fixed_response_tf(action.get("fixed_response")),
        }
        for action in ordered_actions(actions)
    ]


def _conditions(conditions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    values = []
    for item in conditions:
        host = (item.get("host_header") or [{}])[0]; path = (item.get("path_pattern") or [{}])[0]
        field = "host-header" if item.get("host_header") else "path-pattern" if item.get("path_pattern") else item.get("field")
        values.append({"field": field, "values": sorted(item.get("values") or host.get("values") or path.get("values") or [])})
    return sorted(values, key=repr)
def _redirect_tf(value: Any) -> list[dict[str, Any]]:
    if not value: return []
    item = value[0] if isinstance(value, list) else value; return [{"protocol": item.get("protocol"), "host": item.get("host"), "port": item.get("port"), "path": item.get("path"), "query": item.get("query"), "status_code": item.get("status_code")}]
def _fixed_response_tf(value: Any) -> list[dict[str, Any]]:
    if not value: return []
    item = value[0] if isinstance(value, list) else value; return [{"content_type": item.get("content_type"), "message_body": item.get("message_body"), "status_code": item.get("status_code")}]
def _forward_tf(action: dict[str, Any], target_groups: dict[str, str]) -> list[dict[str, Any]]:
    values = []
    for forward in action.get("forward") or []:
        for target in forward.get("target_group") or []:
            arn = target.get("arn"); values.append({"target_group": target_groups.get(arn, arn), "weight": target.get("weight")})
    if not values and action.get("target_group_arn"): values.append({"target_group": target_groups.get(action["target_group_arn"], action["target_group_arn"]), "weight": None})
    return sorted(values, key=repr)
def _deduplicate(values: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return list({json.dumps(value, default=str, sort_keys=True): value for value in values}.values())
