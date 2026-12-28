"""Composable severity policies applied after provider-neutral drift detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from driftctl.iam import admin_grants, wildcard_trust_grants
from driftctl.models import DriftType, Finding, RemediationRecommendation, ResourceCategory, Severity


@dataclass(frozen=True)
class SeverityDecision:
    severity: Severity
    reason: str
    remediation: RemediationRecommendation


class SeverityRule(Protocol):
    def evaluate(self, finding: Finding) -> SeverityDecision | None: ...


def classify_finding(finding: Finding, rules: list[SeverityRule]) -> Finding:
    for rule in rules:
        decision = rule.evaluate(finding)
        if decision:
            finding.severity = decision.severity
            finding.severity_reason = decision.reason
            finding.remediation = decision.remediation
            return finding
    raise ValueError(f"No severity rule matched {finding.identity.key}")


class DangerousSecurityGroupIngressRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if has_new_dangerous_ingress(finding):
            return SeverityDecision(
                Severity.CRITICAL,
                "DangerousSecurityGroupIngressRule: SSH, RDP, or all ports are exposed to 0.0.0.0/0.",
                RemediationRecommendation(
                    "Remove the public administrative ingress and restore least-privilege network access.",
                    ("Review the source and approval for the ingress rule.", "Constrain the CIDR and port in Terraform.", "Run terraform plan and obtain approval before apply."),
                ),
            )
        return None


class S3ProtectionRegressionRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.drift_type is not DriftType.MODIFIED or finding.category is not ResourceCategory.STORAGE:
            return None
        public_access = finding.changes.get("public_access_block")
        encryption = finding.changes.get("encryption")
        public_weakened = public_access and _public_access_weakened(public_access["expected"], public_access["live"])
        encryption_weakened = encryption and bool(encryption["expected"]) and not bool(encryption["live"])
        if public_weakened or encryption_weakened:
            return SeverityDecision(
                Severity.SEVERE,
                "S3ProtectionRegressionRule: expected S3 public-access protection or default encryption was weakened.",
                RemediationRecommendation(
                    "Restore the approved S3 protection controls through Terraform.",
                    ("Confirm whether the change was an approved emergency action.", "Restore public-access-block and encryption settings in Terraform.", "Review a Terraform plan before any apply."),
                ),
            )
        return None


class UnexpectedPublicRouteRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.category is not ResourceCategory.NETWORKING or finding.identity.resource_type != "route_table":
            return None
        if finding.drift_type is DriftType.MODIFIED and "routes" not in finding.changes:
            return None
        snapshot = finding.live
        if snapshot and any(route.get("target_type") == "internet_gateway" and (route.get("destination_ipv4") == "0.0.0.0/0" or route.get("destination_ipv6") == "::/0") for route in snapshot.attributes.get("routes", [])):
            return SeverityDecision(Severity.SEVERE, "UnexpectedPublicRouteRule: a route table exposes a default IPv4 route through an internet gateway.", RemediationRecommendation("Confirm the public route is intentional before retaining it.", ("Review attached subnet associations.", "Restrict or remove the route in Terraform after approval.")))
        return None


class PermissiveNetworkAclRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.category is not ResourceCategory.NETWORKING or finding.identity.resource_type != "network_acl":
            return None
        if finding.drift_type is DriftType.MODIFIED and "entries" not in finding.changes:
            return None
        snapshot = finding.live
        if snapshot and any(not entry.get("egress") and entry.get("action") == "allow" and (entry.get("cidr_block") == "0.0.0.0/0" or entry.get("ipv6_cidr_block") == "::/0") and entry.get("protocol") == "-1" for entry in snapshot.attributes.get("entries", [])):
            return SeverityDecision(Severity.SEVERE, "PermissiveNetworkAclRule: inbound network ACL permits all traffic from 0.0.0.0/0.", RemediationRecommendation("Restrict the ACL entry to approved sources and protocols.", ("Confirm the entry is not a temporary exception.", "Reconcile the ACL through a reviewed Terraform change.")))
        return None


class IamRolePolicyRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.identity.resource_type != "iam_role" or not finding.live:
            return None
        attrs = finding.live.attributes
        fields = finding.changes if finding.drift_type is DriftType.MODIFIED else attrs
        managed = "managed_policy_arns" in fields and _has_administrator_access(attrs.get("managed_policy_arns", []))
        grants = list(admin_grants(attrs.get("inline_policies", []))) if "inline_policies" in fields else []
        trust = list(wildcard_trust_grants(attrs.get("trust_policy", {}))) if "trust_policy" in fields else []

        if managed or any("Condition" not in grant for grant in grants):
            return SeverityDecision(
                Severity.CRITICAL,
                "IamRolePolicyRule: the role has AdministratorAccess or allows all actions on all resources.",
                RemediationRecommendation(
                    "Review administrative access with the role owner.",
                    ("Limit the Terraform policy to the actions and resources the role needs.",),
                ),
            )
        if any("Condition" not in grant for grant in trust):
            return SeverityDecision(
                Severity.SEVERE,
                "IamRolePolicyRule: the role allows a wildcard principal to assume it without a condition.",
                RemediationRecommendation(
                    "Review which principals can assume this role.",
                    ("Restrict the trust policy to approved principals and conditions in Terraform.",),
                ),
            )
        if grants or trust:
            return SeverityDecision(
                Severity.MODERATE,
                "IamRolePolicyRule: review the conditions on the wildcard permission.",
                RemediationRecommendation(
                    "Review the policy conditions with the role owner.",
                    ("DriftCTL cannot evaluate these conditions. Check which requests they allow.",),
                ),
            )
        return None


class DnsRecordChangeRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.drift_type is DriftType.MODIFIED and finding.identity.resource_type == "route53_record":
            return SeverityDecision(Severity.MODERATE, "DnsRecordChangeRule: Route 53 record values differ from Terraform state.", RemediationRecommendation("Validate the DNS target before reconciliation.", ("Confirm the intended record owner and destination.", "Reconcile the record through a reviewed Terraform change.")))
        return None


class RdsPublicAccessRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.identity.resource_type != "rds_db_instance" or finding.drift_type not in {DriftType.MODIFIED, DriftType.UNMANAGED}:
            return None
        if finding.live and finding.live.attributes.get("publicly_accessible"):
            return SeverityDecision(
                Severity.SEVERE,
                "RdsPublicAccessRule: an RDS DB instance is publicly accessible.",
                RemediationRecommendation(
                    "Review and remove public database exposure through an approved Terraform change.",
                    ("Validate whether public reachability is explicitly required.", "Prefer private subnets and restricted security groups.", "Review terraform plan and obtain approval before apply."),
                ),
            )
        return None


class RdsProtectionRegressionRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.identity.resource_type != "rds_db_instance" or finding.drift_type is not DriftType.MODIFIED:
            return None
        encryption = finding.changes.get("storage_encrypted")
        deletion = finding.changes.get("deletion_protection")
        encryption_weakened = bool(encryption and encryption.get("expected") and not encryption.get("live"))
        deletion_weakened = bool(deletion and deletion.get("expected") and not deletion.get("live"))
        if encryption_weakened or deletion_weakened:
            return SeverityDecision(
                Severity.SEVERE,
                "RdsProtectionRegressionRule: expected encryption or deletion protection was weakened.",
                RemediationRecommendation("Restore the approved RDS protection settings after review.", ("Confirm whether the change was authorized.", "Review terraform plan and obtain approval before apply.")),
            )
        return None


class EcsPublicIpRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if has_new_ecs_public_ip_risk(finding):
            return SeverityDecision(
                Severity.MODERATE,
                "EcsPublicIpRule: ECS tasks are configured to receive public IP addresses.",
                RemediationRecommendation(
                    "Validate that direct task internet reachability is required.",
                    ("Review subnet routes and security groups.", "Prefer private task networking when the service design permits it.", "Reconcile through a reviewed Terraform plan after approval."),
                ),
            )
        return None


class LogRetentionChangeRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.identity.resource_type != "cloudwatch_log_group" or finding.drift_type is not DriftType.MODIFIED:
            return None
        change = finding.changes.get("retention_in_days")
        if not change:
            return None
        expected, live = change.get("expected"), change.get("live")
        weakened = expected is not None and (live is None or isinstance(live, int) and live < expected)
        severity = Severity.MODERATE if weakened else Severity.MINOR
        return SeverityDecision(
            severity,
            "LogRetentionChangeRule: CloudWatch log retention differs from the approved Terraform setting.",
            RemediationRecommendation(
                "Confirm the required operational and compliance retention period.",
                ("Estimate storage and investigation-history impact.", "Reconcile retention through a reviewed Terraform plan after approval."),
            ),
        )


class LambdaExecutionRoleChangeRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if (
            finding.identity.resource_type == "lambda_function"
            and finding.drift_type is DriftType.MODIFIED
            and "role_arn" in finding.changes
        ):
            return SeverityDecision(
                Severity.SEVERE,
                "LambdaExecutionRoleChangeRule: the Lambda execution role differs from the approved Terraform configuration.",
                RemediationRecommendation(
                    "Validate the function's execution identity and effective permissions before reconciliation.",
                    (
                        "Review both roles and their attached policies for privilege changes.",
                        "Confirm the intended role with the workload owner.",
                        "Reconcile through a reviewed Terraform plan after approval.",
                    ),
                ),
            )
        return None


class EventBridgeScheduleChangeRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if (
            finding.identity.resource_type != "eventbridge_scheduled_rule"
            or finding.drift_type is not DriftType.MODIFIED
            or not {"schedule_expression", "enabled", "targets"}.intersection(finding.changes)
        ):
            return None
        enabled = finding.changes.get("enabled", {})
        disabled = enabled.get("expected") is True and enabled.get("live") is False
        severity = Severity.SEVERE if disabled else Severity.MODERATE
        return SeverityDecision(
            severity,
            "EventBridgeScheduleChangeRule: the schedule, enabled state, or target set differs from Terraform.",
            RemediationRecommendation(
                "Confirm the intended invocation timing and targets before reconciliation.",
                (
                    "Review the rule schedule, state, and every target ARN.",
                    "Check downstream workload and retry implications.",
                    "Reconcile through a reviewed Terraform plan after approval.",
                ),
            ),
        )


class EksPublicEndpointRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if has_new_eks_public_endpoint_risk(finding):
            return SeverityDecision(
                Severity.SEVERE,
                "EksPublicEndpointRule: the EKS API endpoint is newly reachable from an unrestricted public CIDR.",
                RemediationRecommendation(
                    "Restrict EKS control-plane access to approved networks.",
                    (
                        "Confirm whether public API access is explicitly required.",
                        "Prefer private endpoint access or tightly scoped public CIDRs.",
                        "Reconcile through a reviewed Terraform plan after approval.",
                    ),
                ),
            )
        return None


class EksControlPlaneSecurityChangeRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if (
            finding.identity.resource_type == "eks_cluster"
            and finding.drift_type is DriftType.MODIFIED
            and {"role_arn", "encryption_config", "access_config"}.intersection(
                finding.changes
            )
        ):
            return SeverityDecision(
                Severity.SEVERE,
                "EksControlPlaneSecurityChangeRule: EKS identity, encryption, or authentication configuration differs from Terraform.",
                RemediationRecommendation(
                    "Validate the EKS control-plane security configuration before reconciliation.",
                    (
                        "Review the cluster role, secrets-encryption key, and authentication mode.",
                        "Confirm the intended access model with the cluster owner.",
                        "Reconcile through a reviewed Terraform plan after approval.",
                    ),
                ),
            )
        return None


class MissingResourceRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.drift_type is DriftType.MISSING:
            expected = finding.expected.attributes if finding.expected else {}
            actions = [
                "Make sure that the AWS account, Region and tag filters are correct.",
                "Review deletion events and dependent services.",
            ]
            if finding.identity.resource_type == "security_group" and has_dangerous_ingress(expected.get("ingress", [])):
                actions.append("Review the public access in Terraform before restoring this group.")
            if finding.identity.resource_type == "iam_role" and _has_administrator_access(expected.get("managed_policy_arns", [])):
                actions.append("Review the AdministratorAccess policy in Terraform before restoring this role.")
            actions.append("Review the Terraform plan before you approve any changes.")
            return SeverityDecision(
                Severity.SEVERE,
                "MissingResourceRule: a Terraform-managed resource is absent from the live inventory.",
                RemediationRecommendation(
                    "Investigate deletion before recreating the expected resource.",
                    tuple(actions),
                ),
            )
        return None


class UnmanagedRiskRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.drift_type is not DriftType.UNMANAGED or not finding.live:
            return None
        attrs = finding.live.attributes
        risky_network = finding.category is ResourceCategory.NETWORKING and has_dangerous_ingress(attrs.get("ingress", []))
        risky_storage = finding.category is ResourceCategory.STORAGE and _public_access_weakened(
            {"block_public_acls": True, "ignore_public_acls": True, "block_public_policy": True, "restrict_public_buckets": True},
            attrs.get("public_access_block", {}),
        )
        risky_compute = finding.category is ResourceCategory.COMPUTE and bool(attrs.get("associate_public_ip_address"))
        if risky_network or risky_storage or risky_compute:
            return SeverityDecision(
                Severity.SEVERE,
                "UnmanagedRiskRule: an unmanaged resource has public exposure or unsafe security configuration.",
                RemediationRecommendation(
                    "Contain the exposure, then either import the resource or remove it through an approved change.",
                    ("Verify the resource owner and business purpose.", "Restrict exposure immediately under incident/change-control policy.", "Import to Terraform or remove it after approval."),
                ),
            )
        return None


class TagOnlyRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.drift_type is DriftType.MODIFIED and set(finding.changes) <= {"tags"}:
            return SeverityDecision(
                Severity.MINOR,
                "TagOnlyRule: only metadata tags differ from the expected inventory.",
                RemediationRecommendation(
                    "Reconcile tags after confirming the intended ownership metadata.",
                    ("Confirm authoritative tags with the resource owner.", "Update Terraform or the live tags through an approved change."),
                ),
            )
        return None


class DefaultModifiedRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.drift_type is DriftType.MODIFIED:
            return SeverityDecision(Severity.MODERATE, "DefaultModifiedRule: meaningful configuration differs from Terraform state.", _generic_remediation())
        return None


class DefaultUnmanagedRule:
    def evaluate(self, finding: Finding) -> SeverityDecision | None:
        if finding.drift_type is DriftType.UNMANAGED:
            return SeverityDecision(Severity.MODERATE, "DefaultUnmanagedRule: resource exists outside the expected Terraform inventory.", _generic_remediation())
        return None


def has_new_dangerous_ingress(finding: Finding) -> bool:
    if not finding.live or finding.category is not ResourceCategory.NETWORKING:
        return False
    if finding.drift_type is DriftType.UNMANAGED:
        return has_dangerous_ingress(finding.live.attributes.get("ingress", []))
    if finding.drift_type is not DriftType.MODIFIED or "ingress" not in finding.changes:
        return False
    previous = finding.changes["ingress"].get("expected") or []
    additions = [rule for rule in finding.live.attributes.get("ingress", []) if rule not in previous]
    return has_dangerous_ingress(additions)


def has_dangerous_ingress(rules: list[dict[str, object]]) -> bool:
    for rule in rules:
        if "0.0.0.0/0" not in rule.get("cidr_blocks", []):
            continue
        protocol = str(rule.get("protocol"))
        from_port, to_port = rule.get("from_port"), rule.get("to_port")
        if protocol == "-1" or (isinstance(from_port, int) and isinstance(to_port, int) and from_port <= 0 and to_port >= 65535):
            return True
        if isinstance(from_port, int) and isinstance(to_port, int) and any(from_port <= port <= to_port for port in (22, 3389)):
            return True
    return False


def has_new_ecs_public_ip_risk(finding: Finding) -> bool:
    if finding.identity.resource_type != "ecs_service" or not finding.live:
        return False
    live_network = finding.live.attributes.get("network_configuration", {})
    if not live_network.get("assign_public_ip"):
        return False
    if finding.drift_type is DriftType.UNMANAGED:
        return True
    if finding.drift_type is not DriftType.MODIFIED:
        return False
    change = finding.changes.get("network_configuration")
    if not change:
        return False
    expected_network = change.get("expected") or {}
    changed_live_network = change.get("live") or {}
    return changed_live_network.get("assign_public_ip") is True and expected_network.get("assign_public_ip") is not True


def has_new_eks_public_endpoint_risk(finding: Finding) -> bool:
    if finding.identity.resource_type != "eks_cluster" or not finding.live:
        return False
    live_network = finding.live.attributes.get("network", {})
    live_risk = (
        live_network.get("endpoint_public_access") is True
        and any(
            cidr in {"0.0.0.0/0", "::/0"}
            for cidr in live_network.get("public_access_cidrs", [])
        )
    )
    if not live_risk:
        return False
    if finding.drift_type is DriftType.UNMANAGED:
        return True
    if finding.drift_type is not DriftType.MODIFIED or "network" not in finding.changes:
        return False
    expected_network = finding.changes["network"].get("expected") or {}
    expected_risk = (
        expected_network.get("endpoint_public_access") is True
        and any(
            cidr in {"0.0.0.0/0", "::/0"}
            for cidr in expected_network.get("public_access_cidrs", [])
        )
    )
    return not expected_risk


def _public_access_weakened(expected: object, live: object) -> bool:
    if not isinstance(expected, dict) or not isinstance(live, dict):
        return False
    return any(expected.get(key) is True and live.get(key) is not True for key in expected)


def _generic_remediation() -> RemediationRecommendation:
    return RemediationRecommendation("Reconcile the approved state without applying automatically.", ("Confirm whether the difference is intended.", "Update Terraform or import the resource as appropriate.", "Review a Terraform plan before any apply."))


def default_rules() -> list[SeverityRule]:
    return [
        MissingResourceRule(),
        DangerousSecurityGroupIngressRule(),
        UnexpectedPublicRouteRule(),
        PermissiveNetworkAclRule(),
        IamRolePolicyRule(),
        S3ProtectionRegressionRule(),
        RdsPublicAccessRule(),
        RdsProtectionRegressionRule(),
        EcsPublicIpRule(),
        LogRetentionChangeRule(),
        LambdaExecutionRoleChangeRule(),
        EventBridgeScheduleChangeRule(),
        EksPublicEndpointRule(),
        EksControlPlaneSecurityChangeRule(),
        DnsRecordChangeRule(),
        UnmanagedRiskRule(),
        TagOnlyRule(),
        DefaultModifiedRule(),
        DefaultUnmanagedRule(),
    ]


def _has_administrator_access(policy_arns: list[str]) -> bool:
    return any(arn.endswith(":iam::aws:policy/AdministratorAccess") for arn in policy_arns)
