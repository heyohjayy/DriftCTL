"""Translate boto3 response-shaped inventory into normalized snapshots."""

from __future__ import annotations

from typing import Any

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
from driftctl.adapters.inventory import validate_live_inventory
from driftctl.adapters.load_balancing import is_application_target, ordered_actions
from driftctl.adapters.network_acl import acl_entry
from driftctl.adapters.security_group_rules import canonicalize_security_group_rules
from driftctl.adapters.serverless import (
    eventbridge_rule_configuration,
    lambda_configuration,
)
from driftctl.adapters.storage import encryption_settings, public_access_block
from driftctl.iam import normalize_policy
from driftctl.models import ResourceCategory, ResourceIdentity, ResourceSnapshot


def adapt_boto3_inventory(payload: dict[str, Any]) -> list[ResourceSnapshot]:
    validate_live_inventory(payload)
    snapshots = [_security_group(x) for x in payload.get("SecurityGroups", [])]
    snapshots += [_s3(x) for x in payload.get("Buckets", [])]
    snapshots += [_network(x, "vpc", {"cidr_block": x.get("CidrBlock"), "tags": _tags(x.get("Tags", []))}) for x in payload.get("Vpcs", [])]
    snapshots += [_network(x, "subnet", {"vpc_id": x.get("VpcId"), "cidr_block": x.get("CidrBlock"), "availability_zone": x.get("AvailabilityZone"), "map_public_ip_on_launch": bool(x.get("MapPublicIpOnLaunch")), "tags": _tags(x.get("Tags", []))}) for x in payload.get("Subnets", [])]
    snapshots += [_network(x, "internet_gateway", {"vpc_id": next((a.get("VpcId") for a in x.get("Attachments", []) if a.get("State") == "available"), None), "tags": _tags(x.get("Tags", []))}) for x in payload.get("InternetGateways", [])]
    snapshots += [_route_table(x) for x in payload.get("RouteTables", [])]
    snapshots += [_nacl(x) for x in payload.get("NetworkAcls", [])]
    for reservation in payload.get("Reservations", []):
        snapshots += [
            _instance(x)
            for x in reservation.get("Instances", [])
            if not _autoscaling_group_name(x)
        ]
    subnets = {x.get("SubnetId"): x.get("VpcId") for x in payload.get("Subnets", [])}
    snapshots += [_nat_gateway(x, subnets) for x in payload.get("NatGateways", []) if x.get("State") != "deleted"]
    raw_load_balancers = [x for x in payload.get("LoadBalancers", []) if x.get("Type", "application") == "application"]
    load_balancers = [_load_balancer(x) for x in raw_load_balancers]; snapshots += load_balancers
    load_balancer_names = {x.get("LoadBalancerArn"): _resource_name(x, "LoadBalancerName") for x in raw_load_balancers}
    load_balancer_tags = {x.get("LoadBalancerArn"): _tags(x.get("Tags", [])) for x in raw_load_balancers}
    raw_target_groups = payload.get("TargetGroups", [])
    snapshots += [
        _target_group(x) for x in raw_target_groups
        if is_application_target(x.get("Protocol"), x.get("LoadBalancerArns"))
    ]
    target_group_names = dict(payload.get("TargetGroupReferences", {})); target_group_names.update({x.get("TargetGroupArn"): _resource_name(x, "TargetGroupName") for x in raw_target_groups})
    listener_names: dict[str, str] = {}
    for load_balancer_arn, listeners in payload.get("Listeners", {}).items():
        if load_balancer_arn not in load_balancer_names:
            continue
        for listener in listeners:
            snapshot = _listener(listener, load_balancer_names.get(load_balancer_arn, load_balancer_arn), load_balancer_tags.get(load_balancer_arn, {}), target_group_names)
            snapshots.append(snapshot); listener_names[listener.get("ListenerArn")] = snapshot.identity.name
    for listener_arn, rules in payload.get("ListenerRules", {}).items():
        listener_name = listener_names.get(listener_arn)
        if listener_name: snapshots += [_listener_rule(x, listener_name, load_balancer_tags.get(_listener_load_balancer_arn(listener_arn, payload), {}), target_group_names) for x in rules if not x.get("IsDefault")]
    snapshots += [_db_instance(x) for x in payload.get("DBInstances", [])]
    raw_clusters = payload.get("ECSClusters", [])
    cluster_names = {x.get("clusterArn"): x.get("clusterName") for x in raw_clusters}
    cluster_tags = {x.get("clusterArn"): _tags(x.get("tags", x.get("Tags", []))) for x in raw_clusters}
    task_tags = _ecs_task_definition_tags(payload.get("ECSServices", []), cluster_tags)
    snapshots += [_ecs_cluster(x) for x in raw_clusters]
    snapshots += [_ecs_capacity_provider(x) for x in payload.get("ECSCapacityProviders", [])]
    snapshots += [_ecs_task_definition(x, task_tags) for x in payload.get("ECSTaskDefinitions", [])]
    snapshots += [_ecs_service(x, cluster_names, cluster_tags, target_group_names) for x in payload.get("ECSServices", [])]
    snapshots += [_log_group(x) for x in payload.get("LogGroups", [])]
    snapshots += [_lambda_function(x) for x in payload.get("LambdaFunctions", [])]
    snapshots += [_eventbridge_rule(x) for x in payload.get("EventBridgeRules", [])]
    snapshots += [_eks_cluster(x) for x in payload.get("EKSClusters", [])]
    eks_tags = {x.get("name"): _tags(x.get("tags")) for x in payload.get("EKSClusters", [])}
    snapshots += [_eks_node_group(x, eks_tags) for x in payload.get("EKSNodegroups", [])]
    snapshots += [_role(x) for x in payload.get("IamRoles", [])]
    snapshots += [_profile(x) for x in payload.get("InstanceProfiles", [])]
    zones = [_zone(x) for x in payload.get("HostedZones", [])]; snapshots += zones
    zone_tags = {x["Id"]: _tags(x.get("Tags", [])) for x in payload.get("HostedZones", [])}
    zone_names = {x["Id"]: x.get("Name", "").rstrip(".") for x in payload.get("HostedZones", [])}
    for zone_id, records in payload.get("RecordSets", {}).items():
        if zone_id in zone_names: snapshots += [_record(x, zone_id, zone_names[zone_id], zone_tags[zone_id]) for x in records]
    return snapshots


def _tags(tags: list[dict[str, str]] | dict[str, str] | None) -> dict[str, str]:
    if not tags: return {}
    if isinstance(tags, dict): return dict(tags)
    return {(x.get("Key") or x.get("key")): (x.get("Value") or x.get("value", "")) for x in tags if x.get("Key") or x.get("key")}
def _name(tags: dict[str, str], fallback: str) -> str: return tags.get("Name") or fallback
def _network(raw: dict[str, Any], kind: str, attrs: dict[str, Any]) -> ResourceSnapshot:
    field = {"vpc": "VpcId", "subnet": "SubnetId", "internet_gateway": "InternetGatewayId"}[kind]
    resource_id = raw.get(field)
    name = _name(attrs["tags"], resource_id or "unknown")
    return ResourceSnapshot(ResourceIdentity("aws", kind, name, resource_id), ResourceCategory.NETWORKING, attrs)


def _security_group(group: dict[str, Any]) -> ResourceSnapshot:
    normalize = lambda p: {"from_port": p.get("FromPort"), "to_port": p.get("ToPort"), "protocol": p.get("IpProtocol"), "cidr_blocks": sorted(x["CidrIp"] for x in p.get("IpRanges", []) if "CidrIp" in x), "ipv6_cidr_blocks": sorted(x["CidrIpv6"] for x in p.get("Ipv6Ranges", []) if "CidrIpv6" in x), "prefix_list_ids": sorted(x["PrefixListId"] for x in p.get("PrefixListIds", []) if "PrefixListId" in x), "security_group_ids": sorted(x["GroupId"] for x in p.get("UserIdGroupPairs", []) if "GroupId" in x)}
    return ResourceSnapshot(ResourceIdentity("aws", "security_group", group.get("GroupName") or group["GroupId"], group.get("GroupId")), ResourceCategory.NETWORKING, {"vpc_id": group.get("VpcId"), "ingress": canonicalize_security_group_rules(normalize(p) for p in group.get("IpPermissions", [])), "egress": canonicalize_security_group_rules(normalize(p) for p in group.get("IpPermissionsEgress", [])), "tags": _tags(group.get("Tags", []))})


def _s3(bucket: dict[str, Any]) -> ResourceSnapshot:
    rules = bucket.get("BucketEncryption", {}).get("Rules", [])
    settings = (rules[0].get("ApplyServerSideEncryptionByDefault") or {}) if rules else {}
    return ResourceSnapshot(
        ResourceIdentity("aws", "s3_bucket", bucket["Name"]), ResourceCategory.STORAGE,
        {"bucket": bucket["Name"], "tags": _tags(bucket.get("Tags", [])),
         "public_access_block": public_access_block(bucket.get("PublicAccessBlockConfiguration", {})),
         "encryption": encryption_settings(settings)},
    )


def _instance(x: dict[str, Any]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", [])); return ResourceSnapshot(ResourceIdentity("aws", "instance", _name(tags, x["InstanceId"]), x["InstanceId"]), ResourceCategory.COMPUTE, {"instance_type": x.get("InstanceType"), "ami": x.get("ImageId"), "subnet_id": x.get("SubnetId"), "associate_public_ip_address": bool(x.get("PublicIpAddress")), "security_group_ids": sorted(g["GroupId"] for g in x.get("SecurityGroups", [])), "tags": tags})


def _resource_name(x: dict[str, Any], field: str) -> str:
    tags = _tags(x.get("Tags", [])); return _name(tags, x.get(field, "unknown"))
def _nat_gateway(x: dict[str, Any], subnets: dict[str, Any]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", [])); subnet = x.get("SubnetId"); return ResourceSnapshot(ResourceIdentity("aws", "nat_gateway", _name(tags, x.get("NatGatewayId", "unknown")), x.get("NatGatewayId")), ResourceCategory.NETWORKING, {"subnet_id": subnet, "vpc_id": x.get("VpcId") or subnets.get(subnet), "allocation_ids": sorted(address.get("AllocationId") for address in x.get("NatGatewayAddresses", []) if address.get("AllocationId")), "connectivity_type": x.get("ConnectivityType") or "public", "state": x.get("State"), "tags": tags})
def _load_balancer(x: dict[str, Any]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", [])); return ResourceSnapshot(ResourceIdentity("aws", "application_load_balancer", _name(tags, x.get("LoadBalancerName", "unknown")), x.get("LoadBalancerArn")), ResourceCategory.NETWORKING, {"scheme": x.get("Scheme"), "ip_address_type": x.get("IpAddressType") or "ipv4", "subnet_ids": sorted(availability_zone.get("SubnetId") for availability_zone in x.get("AvailabilityZones", []) if availability_zone.get("SubnetId")), "security_group_ids": sorted(x.get("SecurityGroups", [])), "tags": tags})
def _target_group(x: dict[str, Any]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", [])); return ResourceSnapshot(ResourceIdentity("aws", "target_group", _name(tags, x.get("TargetGroupName", "unknown")), x.get("TargetGroupArn")), ResourceCategory.NETWORKING, {"vpc_id": x.get("VpcId"), "protocol": x.get("Protocol"), "port": x.get("Port"), "target_type": x.get("TargetType") or "instance", "health_check": _health_check_live(x), "tags": tags})
def _listener_certificate(certificates: list[dict[str, Any]]) -> str | None:
    # DescribeListeners returns only the default certificate and omits IsDefault.
    if len(certificates) == 1 and "IsDefault" not in certificates[0]:
        return certificates[0].get("CertificateArn")
    return next((c.get("CertificateArn") for c in certificates if c.get("IsDefault")), None)


def _listener(x: dict[str, Any], load_balancer: str, inherited_tags: dict[str, str], target_groups: dict[str, str]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", [])) or inherited_tags; return ResourceSnapshot(ResourceIdentity("aws", "load_balancer_listener", f"{load_balancer}|{x.get('Protocol')}|{x.get('Port')}", x.get("ListenerArn")), ResourceCategory.NETWORKING, {"load_balancer": load_balancer, "protocol": x.get("Protocol"), "port": x.get("Port"), "ssl_policy": _none_if_blank(x.get("SslPolicy")), "certificate_arn": _listener_certificate(x.get("Certificates", [])), "default_actions": _actions_live(x.get("DefaultActions", []), target_groups), "tags": tags})
def _listener_rule(x: dict[str, Any], listener: str, inherited_tags: dict[str, str], target_groups: dict[str, str]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", [])) or inherited_tags; return ResourceSnapshot(ResourceIdentity("aws", "load_balancer_listener_rule", f"{listener}|{x.get('Priority')}", x.get("RuleArn")), ResourceCategory.NETWORKING, {"listener": listener, "priority": str(x.get("Priority")), "conditions": _conditions_live(x.get("Conditions", [])), "actions": _actions_live(x.get("Actions", []), target_groups), "tags": tags})
def _listener_load_balancer_arn(listener_arn: str, payload: dict[str, Any]) -> str | None:
    for load_balancer_arn, listeners in payload.get("Listeners", {}).items():
        if any(listener.get("ListenerArn") == listener_arn for listener in listeners): return load_balancer_arn
    return None
def _health_check_live(x: dict[str, Any]) -> dict[str, Any]: return {"enabled": bool(x.get("HealthCheckEnabled", True)), "protocol": x.get("HealthCheckProtocol"), "port": x.get("HealthCheckPort"), "path": x.get("HealthCheckPath"), "interval": x.get("HealthCheckIntervalSeconds"), "timeout": x.get("HealthCheckTimeoutSeconds"), "healthy_threshold": x.get("HealthyThresholdCount"), "unhealthy_threshold": x.get("UnhealthyThresholdCount"), "matcher": x.get("Matcher", {}).get("HttpCode")}
def _actions_live(actions: list[dict[str, Any]], target_groups: dict[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "type": action.get("Type"),
            "target_groups": _forward_live(action, target_groups),
            "redirect": _redirect_live(action.get("RedirectConfig")),
            "fixed_response": _fixed_response_live(action.get("FixedResponseConfig")),
        }
        for action in ordered_actions(actions)
    ]


def _redirect_live(value: dict[str, Any] | None) -> list[dict[str, Any]]: return [] if not value else [{"protocol": value.get("Protocol"), "host": value.get("Host"), "port": value.get("Port"), "path": value.get("Path"), "query": value.get("Query"), "status_code": value.get("StatusCode")}]
def _fixed_response_live(value: dict[str, Any] | None) -> list[dict[str, Any]]: return [] if not value else [{"content_type": value.get("ContentType"), "message_body": value.get("MessageBody"), "status_code": value.get("StatusCode")}]
def _forward_live(action: dict[str, Any], target_groups: dict[str, str]) -> list[dict[str, Any]]:
    values = []
    for target in action.get("ForwardConfig", {}).get("TargetGroups", []):
        arn = target.get("TargetGroupArn"); values.append({"target_group": target_groups.get(arn, arn), "weight": target.get("Weight")})
    if not values and action.get("TargetGroupArn"): values.append({"target_group": target_groups.get(action["TargetGroupArn"], action["TargetGroupArn"]), "weight": None})
    return sorted(values, key=repr)
def _conditions_live(conditions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    values = []
    for item in conditions:
        config = item.get("HostHeaderConfig") or item.get("PathPatternConfig") or {}; values.append({"field": item.get("Field"), "values": sorted(item.get("Values") or config.get("Values", []))})
    return sorted(values, key=repr)
def _db_instance(x: dict[str, Any]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags"))
    identifier = x.get("DBInstanceIdentifier", "unknown")
    return ResourceSnapshot(
        ResourceIdentity("aws", "rds_db_instance", _name(tags, identifier), x.get("DbiResourceId")),
        ResourceCategory.DATABASE,
        {
            "identifier": identifier,
            "engine": x.get("Engine"),
            "engine_version": x.get("EngineVersion"),
            "instance_class": x.get("DBInstanceClass"),
            "allocated_storage": x.get("AllocatedStorage"),
            "storage_type": x.get("StorageType"),
            "storage_encrypted": bool(x.get("StorageEncrypted")),
            "publicly_accessible": bool(x.get("PubliclyAccessible")),
            "vpc_security_group_ids": sorted(group.get("VpcSecurityGroupId") for group in x.get("VpcSecurityGroups", []) if group.get("VpcSecurityGroupId")),
            "db_subnet_group_name": x.get("DBSubnetGroup", {}).get("DBSubnetGroupName"),
            "backup_retention_period": x.get("BackupRetentionPeriod"),
            "deletion_protection": bool(x.get("DeletionProtection")),
            "multi_az": bool(x.get("MultiAZ")),
            "port": x.get("Endpoint", {}).get("Port") or x.get("Port"),
            "copy_tags_to_snapshot": bool(x.get("CopyTagsToSnapshot")),
            "tags": tags,
        },
    )


def _ecs_cluster(x: dict[str, Any]) -> ResourceSnapshot:
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_cluster", x.get("clusterName") or str(x.get("clusterArn", "unknown")).rsplit("/", 1)[-1]),
        ResourceCategory.COMPUTE,
        {
            "settings": cluster_settings(x.get("settings")),
            "capacity_providers": custom_capacity_providers(x.get("capacityProviders")),
            "default_capacity_provider_strategy": custom_capacity_provider_strategy(
                x.get("defaultCapacityProviderStrategy")
            ),
            "tags": _tags(x.get("tags", x.get("Tags", []))),
        },
    )


def _ecs_capacity_provider(x: dict[str, Any]) -> ResourceSnapshot:
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_capacity_provider", x.get("name", "unknown")),
        ResourceCategory.COMPUTE,
        {
            "auto_scaling_group_provider": auto_scaling_group_provider(x.get("autoScalingGroupProvider")),
            "tags": _tags(x.get("tags", x.get("Tags", []))),
        },
    )


def _ecs_task_definition_tags(services: list[dict[str, Any]], cluster_tags: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    tags: dict[str, dict[str, str]] = {}
    for service in services:
        reference = task_definition_ref(service.get("taskDefinition"))
        if reference:
            own_tags = _tags(service.get("tags", service.get("Tags", [])))
            tags[reference] = own_tags or cluster_tags.get(service.get("clusterArn"), {})
    return tags


def _ecs_task_definition(x: dict[str, Any], inherited_tags: dict[str, dict[str, str]]) -> ResourceSnapshot:
    ephemeral = x.get("ephemeralStorage") or {}
    identity = task_definition_ref(x.get("taskDefinitionArn")) or f"{x.get('family')}:{x.get('revision')}"
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_task_definition", identity),
        ResourceCategory.COMPUTE,
        {
            "family": x.get("family"),
            "revision": x.get("revision"),
            "network_mode": x.get("networkMode"),
            "requires_compatibilities": sorted(x.get("requiresCompatibilities", [])),
            "cpu": _string_or_none(x.get("cpu")),
            "memory": _string_or_none(x.get("memory")),
            "execution_role_arn": x.get("executionRoleArn"),
            "task_role_arn": x.get("taskRoleArn"),
            "runtime_platform": runtime_platform(x.get("runtimePlatform")),
            "ephemeral_storage_gib": ephemeral.get("sizeInGiB"),
            "ipc_mode": x.get("ipcMode"),
            "pid_mode": x.get("pidMode"),
            "placement_constraints": placement_constraints(x.get("placementConstraints")),
            "container_definitions": container_definitions(x.get("containerDefinitions")),
            "tags": _tags(x.get("tags", x.get("Tags", []))) or inherited_tags.get(identity, {}),
        },
    )


def _ecs_service(
    x: dict[str, Any],
    cluster_names: dict[str, str],
    cluster_tags: dict[str, dict[str, str]],
    target_groups: dict[str, str],
) -> ResourceSnapshot:
    cluster_ref = x.get("clusterArn") or x.get("cluster") or "default"
    cluster = cluster_names.get(cluster_ref, str(cluster_ref).rsplit("/", 1)[-1])
    network = x.get("networkConfiguration", {}).get("awsvpcConfiguration", {})
    deployment = x.get("deploymentConfiguration", {})
    tags = _tags(x.get("tags", x.get("Tags", []))) or cluster_tags.get(cluster_ref, {})
    return ResourceSnapshot(
        ResourceIdentity("aws", "ecs_service", f"{cluster}|{x.get('serviceName')}"),
        ResourceCategory.COMPUTE,
        {
            "cluster": cluster,
            "task_definition": task_definition_ref(x.get("taskDefinition")),
            "desired_count": x.get("desiredCount"),
            "launch_type": launch_type(x.get("launchType")),
            "capacity_provider_strategy": capacity_provider_strategy(x.get("capacityProviderStrategy")),
            "placement_constraints": placement_constraints(x.get("placementConstraints")),
            "placement_strategy": placement_strategy(x.get("placementStrategy")),
            "network_configuration": {
                "subnets": sorted(network.get("subnets", [])),
                "security_groups": sorted(network.get("securityGroups", [])),
                "assign_public_ip": assign_public_ip(network.get("assignPublicIp")),
            },
            "deployment": {
                "minimum_healthy_percent": deployment.get("minimumHealthyPercent", 100),
                "maximum_percent": deployment.get("maximumPercent", 200),
                "circuit_breaker_enable": deployment.get("deploymentCircuitBreaker", {}).get("enable", False),
                "circuit_breaker_rollback": deployment.get("deploymentCircuitBreaker", {}).get("rollback", False),
            },
            "scheduling_strategy": x.get("schedulingStrategy") or "REPLICA",
            "enable_execute_command": bool(x.get("enableExecuteCommand")),
            "load_balancers": _ecs_load_balancers_live(x.get("loadBalancers", []), target_groups),
            "tags": tags,
        },
    )


def _ecs_load_balancers_live(values: list[dict[str, Any]], target_groups: dict[str, str]) -> list[dict[str, Any]]:
    return sorted(
        ({
            "target_group": target_groups.get(item.get("targetGroupArn"), item.get("targetGroupArn")),
            "container_name": item.get("containerName"),
            "container_port": item.get("containerPort"),
        } for item in values),
        key=repr,
    )


def _autoscaling_group_name(instance: dict[str, Any]) -> str | None:
    return next(
        (
            tag.get("Value")
            for tag in instance.get("Tags", [])
            if tag.get("Key") == "aws:autoscaling:groupName"
        ),
        None,
    )


def _log_group(x: dict[str, Any]) -> ResourceSnapshot:
    return ResourceSnapshot(
        ResourceIdentity("aws", "cloudwatch_log_group", x.get("logGroupName", "unknown")),
        ResourceCategory.OTHER,
        {
            "retention_in_days": x.get("retentionInDays") or None,
            "kms_key_id": _none_if_blank(x.get("kmsKeyId")),
            "log_group_class": x.get("logGroupClass") or "STANDARD",
            "tags": _tags(x.get("tags", x.get("Tags", {}))),
        },
    )


def _lambda_function(x: dict[str, Any]) -> ResourceSnapshot:
    attributes = lambda_configuration(x)
    attributes["tags"] = _tags(x.get("Tags", x.get("tags", {})))
    return ResourceSnapshot(
        ResourceIdentity("aws", "lambda_function", x.get("FunctionName", "unknown")),
        ResourceCategory.COMPUTE,
        attributes,
    )


def _eventbridge_rule(x: dict[str, Any]) -> ResourceSnapshot:
    attributes = eventbridge_rule_configuration(x, x.get("Targets", []))
    attributes["tags"] = _tags(x.get("Tags", x.get("tags", [])))
    return ResourceSnapshot(
        ResourceIdentity(
            "aws",
            "eventbridge_scheduled_rule",
            x.get("Name", "unknown"),
        ),
        ResourceCategory.OTHER,
        attributes,
    )


def _eks_cluster(x: dict[str, Any]) -> ResourceSnapshot:
    attributes = cluster_configuration(x)
    attributes["tags"] = _tags(x.get("tags", {}))
    return ResourceSnapshot(
        ResourceIdentity("aws", "eks_cluster", x.get("name", "unknown")),
        ResourceCategory.COMPUTE,
        attributes,
    )


def _eks_node_group(x: dict[str, Any], cluster_tags: dict[str, dict[str, str]]) -> ResourceSnapshot:
    cluster = x.get("clusterName", "unknown")
    name = x.get("nodegroupName", "unknown")
    attributes = node_group_configuration(x)
    attributes["tags"] = _tags(x.get("tags", {}))
    return ResourceSnapshot(
        ResourceIdentity("aws", "eks_managed_node_group", f"{cluster}|{name}"),
        ResourceCategory.COMPUTE,
        attributes,
        scope_tags=attributes["tags"] or cluster_tags.get(cluster),
    )


def _string_or_none(value: Any) -> str | None:
    return None if value in (None, "") else str(value)


def _route_table(x: dict[str, Any]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", [])); routes = []
    for route in x.get("Routes", []):
        if route.get("GatewayId") == "local" or route.get("Origin") == "CreateRouteTable": continue
        target_key = next((key for key in ("GatewayId", "NatGatewayId", "TransitGatewayId", "VpcPeeringConnectionId", "NetworkInterfaceId", "InstanceId") if route.get(key)), None); target = route.get(target_key) if target_key else None
        routes.append({"destination_ipv4": _none_if_blank(route.get("DestinationCidrBlock")), "destination_ipv6": _none_if_blank(route.get("DestinationIpv6CidrBlock")), "target": target, "target_type": "internet_gateway" if target_key == "GatewayId" and str(target).startswith("igw-") else None})
    associations = [{"subnet_id": a.get("SubnetId")} for a in x.get("Associations", []) if a.get("SubnetId")]
    return ResourceSnapshot(ResourceIdentity("aws", "route_table", _name(tags, x["RouteTableId"]), x["RouteTableId"]), ResourceCategory.NETWORKING, {"vpc_id": x.get("VpcId"), "routes": sorted(routes, key=repr), "associations": sorted(associations, key=repr), "tags": tags})


def _nacl(x: dict[str, Any]) -> ResourceSnapshot:
    tags = _tags(x.get("Tags", []))
    entries = [acl_entry(e) for e in x.get("Entries", []) if not _is_default_nacl_entry(e)]
    associations = [{"subnet_id": a.get("SubnetId")} for a in x.get("Associations", [])]
    return ResourceSnapshot(ResourceIdentity("aws", "network_acl", _name(tags, x["NetworkAclId"]), x["NetworkAclId"]), ResourceCategory.NETWORKING, {"vpc_id": x.get("VpcId"), "entries": sorted(entries, key=repr), "associations": sorted(associations, key=repr), "tags": tags})


def _role(x: dict[str, Any]) -> ResourceSnapshot:
    inline = [
        {**policy, "document": normalize_policy(policy.get("document"))}
        for policy in x.get("InlinePolicies", [])
    ]
    return ResourceSnapshot(
        ResourceIdentity("aws", "iam_role", x["RoleName"], x.get("RoleId")),
        ResourceCategory.IAM,
        {
            "trust_policy": normalize_policy(x.get("AssumeRolePolicyDocument")),
            "managed_policy_arns": sorted(x.get("ManagedPolicyArns", [])),
            "inline_policies": sorted(inline, key=repr),
            "tags": _tags(x.get("Tags", [])),
        },
    )


def _profile(x: dict[str, Any]) -> ResourceSnapshot: return ResourceSnapshot(ResourceIdentity("aws", "iam_instance_profile", x["InstanceProfileName"], x.get("InstanceProfileId")), ResourceCategory.IAM, {"roles": sorted(r["RoleName"] for r in x.get("Roles", [])), "tags": _tags(x.get("Tags", []))})
def _zone(x: dict[str, Any]) -> ResourceSnapshot: return ResourceSnapshot(ResourceIdentity("aws", "route53_hosted_zone", x.get("Name", "").rstrip("."), x["Id"].rsplit("/", 1)[-1]), ResourceCategory.OTHER, {"private_zone": bool(x.get("Config", {}).get("PrivateZone")), "tags": _tags(x.get("Tags", []))})
def _record(x: dict[str, Any], zone_id: str, zone: str, tags: dict[str, str]) -> ResourceSnapshot:
    name, typ = x.get("Name", "").rstrip("."), x.get("Type")
    alias = alias_target(x.get("AliasTarget") or {})
    identity = record_id(zone_id, name, typ, x.get("SetIdentifier"))
    records = sorted(v["Value"] for v in x.get("ResourceRecords") or [] if "Value" in v)
    return ResourceSnapshot(
        ResourceIdentity("aws", "route53_record", f"{zone}|{name}|{typ}", identity),
        ResourceCategory.OTHER,
        {"zone": zone, "name": name, "type": typ, "ttl": None if alias else x.get("TTL"),
         "records": records, "alias": alias, "tags": tags},
        provider_managed=name == zone and typ in {"SOA", "NS"},
    )


def _is_default_nacl_entry(entry: dict[str, Any]) -> bool:
    return entry.get("RuleNumber") == 32767 and entry.get("RuleAction") == "deny"


def _none_if_blank(value: Any) -> Any:
    return None if value in (None, "") else value
