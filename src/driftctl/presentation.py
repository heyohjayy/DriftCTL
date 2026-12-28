"""Read-only operational guidance policies for rendered drift findings."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from driftctl.models import DriftType, Finding
from driftctl.severity_rules import (
    has_new_dangerous_ingress,
    has_new_ecs_public_ip_risk,
    has_new_eks_public_endpoint_risk,
)


class ImpactLevel(StrEnum):
    HIGH = "HIGH"
    LOW = "LOW"
    NONE = "NONE"
    NOT_ASSESSED = "NOT ASSESSED"


@dataclass(frozen=True)
class ImpactAssessment:
    security: ImpactLevel
    cost: ImpactLevel
    availability: ImpactLevel


@dataclass(frozen=True)
class FindingExplanation:
    change: str
    consequence: str


@dataclass(frozen=True)
class RemediationPlan:
    recommended_action: str
    actions: tuple[str, ...]


class ImpactRule(Protocol):
    def evaluate(self, finding: Finding) -> ImpactAssessment | None: ...


class ExplanationRule(Protocol):
    def evaluate(self, finding: Finding) -> FindingExplanation | None: ...


class RemediationRule(Protocol):
    def evaluate(self, finding: Finding) -> RemediationPlan | None: ...


class PublicIngressImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if has_new_dangerous_ingress(finding):
            return ImpactAssessment(ImpactLevel.HIGH, ImpactLevel.NONE, ImpactLevel.LOW)
        return None


class TagOnlyImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if finding.drift_type is DriftType.MODIFIED and set(finding.changes) <= {"tags"}:
            return ImpactAssessment(ImpactLevel.LOW, ImpactLevel.NONE, ImpactLevel.NONE)
        return None


class PublicRdsImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if finding.identity.resource_type == "rds_db_instance" and finding.live and finding.live.attributes.get("publicly_accessible"):
            return ImpactAssessment(ImpactLevel.HIGH, ImpactLevel.NONE, ImpactLevel.NOT_ASSESSED)
        return None


class EcsScaledToZeroImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if finding.identity.resource_type != "ecs_service" or finding.drift_type is not DriftType.MODIFIED:
            return None
        change = finding.changes.get("desired_count")
        if not change:
            return None
        expected, live = change.get("expected"), change.get("live")
        if type(expected) is int and expected > 0 and type(live) is int and live == 0:
            return ImpactAssessment(ImpactLevel.NOT_ASSESSED, ImpactLevel.NONE, ImpactLevel.HIGH)
        return None


class EcsPublicIpImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if has_new_ecs_public_ip_risk(finding):
            return ImpactAssessment(ImpactLevel.LOW, ImpactLevel.LOW, ImpactLevel.NOT_ASSESSED)
        return None


class LogRetentionImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if finding.identity.resource_type == "cloudwatch_log_group" and "retention_in_days" in finding.changes:
            return ImpactAssessment(ImpactLevel.NOT_ASSESSED, ImpactLevel.LOW, ImpactLevel.NONE)
        return None


class LambdaExecutionRoleImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if (
            finding.identity.resource_type == "lambda_function"
            and "role_arn" in finding.changes
        ):
            return ImpactAssessment(ImpactLevel.HIGH, ImpactLevel.NONE, ImpactLevel.LOW)
        return None


class EventBridgeScheduleImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if (
            finding.identity.resource_type != "eventbridge_scheduled_rule"
            or finding.drift_type is not DriftType.MODIFIED
        ):
            return None
        enabled = finding.changes.get("enabled", {})
        availability = (
            ImpactLevel.HIGH
            if enabled.get("expected") is True and enabled.get("live") is False
            else ImpactLevel.LOW
        )
        return ImpactAssessment(
            ImpactLevel.NOT_ASSESSED,
            ImpactLevel.NOT_ASSESSED,
            availability,
        )


class EksPublicEndpointImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment | None:
        if has_new_eks_public_endpoint_risk(finding):
            return ImpactAssessment(
                ImpactLevel.HIGH,
                ImpactLevel.NONE,
                ImpactLevel.NOT_ASSESSED,
            )
        return None


class UnassessedImpactRule:
    def evaluate(self, finding: Finding) -> ImpactAssessment:
        return ImpactAssessment(
            ImpactLevel.NOT_ASSESSED,
            ImpactLevel.NOT_ASSESSED,
            ImpactLevel.NOT_ASSESSED,
        )


class PublicIngressExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation | None:
        if has_new_dangerous_ingress(finding):
            return FindingExplanation(
                "A security-group ingress rule permits public SSH, RDP, or all-port access.",
                "This can expose administrative access to the internet and should be reviewed urgently.",
            )
        return None


class TagOnlyExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation | None:
        if finding.drift_type is DriftType.MODIFIED and set(finding.changes) <= {"tags"}:
            return FindingExplanation(
                "Only resource tags differ from the Terraform inventory.",
                "Metadata drift can affect ownership, cost allocation, and operational governance.",
            )
        return None


class EcsPublicIpExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation | None:
        if has_new_ecs_public_ip_risk(finding):
            return FindingExplanation(
                "The ECS service is configured to assign public IP addresses to its tasks.",
                "Reachability still depends on routes and security groups, but direct public addressing increases exposure and cost considerations.",
            )
        return None


class LogRetentionExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation | None:
        if finding.identity.resource_type == "cloudwatch_log_group" and "retention_in_days" in finding.changes:
            return FindingExplanation(
                "The CloudWatch log retention period differs from Terraform.",
                "This can change investigation history, compliance posture, and retained-log storage cost.",
            )
        return None


class LambdaExecutionRoleExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation | None:
        if (
            finding.identity.resource_type == "lambda_function"
            and "role_arn" in finding.changes
        ):
            return FindingExplanation(
                "The Lambda function uses a different execution role than Terraform specifies.",
                "A role change can alter effective permissions and may prevent the function from accessing required services.",
            )
        return None


class EventBridgeScheduleExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation | None:
        if finding.identity.resource_type == "eventbridge_scheduled_rule" and finding.drift_type is DriftType.MODIFIED:
            return FindingExplanation(
                "The EventBridge schedule, enabled state, or target configuration differs from Terraform.",
                "The workload may run at an unexpected time, stop running, or invoke a different target.",
            )
        return None


class EksPublicEndpointExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation | None:
        if has_new_eks_public_endpoint_risk(finding):
            return FindingExplanation(
                "The EKS Kubernetes API endpoint is reachable from an unrestricted public CIDR.",
                "This increases control-plane exposure and should be limited to approved administrative networks.",
            )
        return None


class GenericExplanationRule:
    def evaluate(self, finding: Finding) -> FindingExplanation:
        resource = readable_resource_type(finding.identity.resource_type)
        if finding.drift_type is DriftType.MISSING:
            return FindingExplanation(
                f"The expected {resource} is absent from the live AWS inventory.",
                "Dependent workloads may not receive the infrastructure Terraform expects.",
            )
        if finding.drift_type is DriftType.UNMANAGED:
            return FindingExplanation(
                f"A live {resource} is not represented in the Terraform inventory.",
                "Its ownership and configuration should be verified before it becomes operational debt.",
            )
        changed = ", ".join(sorted(finding.changes)) or "configuration"
        return FindingExplanation(
            f"The {resource} differs from Terraform in: {changed}.",
            "Review the difference to confirm that the deployed configuration remains intended.",
        )


class SafeReconciliationRule:
    def evaluate(self, finding: Finding) -> RemediationPlan:
        if finding.remediation and (
            finding.drift_type is DriftType.MISSING or finding.identity.resource_type == "iam_role"
        ):
            return RemediationPlan(finding.remediation.summary, finding.remediation.actions)
        resource = readable_resource_type(finding.identity.resource_type)
        return RemediationPlan(
            f"Reconcile the {resource} through the approved infrastructure change process.",
            (
                "If Terraform is the intended state: review terraform plan, obtain approval, then use an approved Terraform apply to restore live AWS.",
                "If the AWS change is intended: update Terraform configuration to match it, review terraform plan, and apply through the approved process.",
                "Do not manually edit Terraform state or apply remediation automatically.",
            ),
        )


def assess_impacts(finding: Finding, rules: tuple[ImpactRule, ...] | None = None) -> ImpactAssessment:
    for rule in rules or default_impact_rules():
        decision = rule.evaluate(finding)
        if decision:
            return decision
    raise ValueError("Impact rules must include a fallback.")


def explain_finding(finding: Finding, rules: tuple[ExplanationRule, ...] | None = None) -> FindingExplanation:
    for rule in rules or default_explanation_rules():
        decision = rule.evaluate(finding)
        if decision:
            return decision
    raise ValueError("Explanation rules must include a fallback.")


def remediation_plan(finding: Finding, rules: tuple[RemediationRule, ...] | None = None) -> RemediationPlan:
    for rule in rules or default_remediation_rules():
        decision = rule.evaluate(finding)
        if decision:
            return decision
    raise ValueError("Remediation rules must include a fallback.")


def default_impact_rules() -> tuple[ImpactRule, ...]:
    return (PublicIngressImpactRule(), PublicRdsImpactRule(), EcsScaledToZeroImpactRule(), EcsPublicIpImpactRule(), LogRetentionImpactRule(), LambdaExecutionRoleImpactRule(), EventBridgeScheduleImpactRule(), EksPublicEndpointImpactRule(), TagOnlyImpactRule(), UnassessedImpactRule())


def default_explanation_rules() -> tuple[ExplanationRule, ...]:
    return (PublicIngressExplanationRule(), EcsPublicIpExplanationRule(), LogRetentionExplanationRule(), LambdaExecutionRoleExplanationRule(), EventBridgeScheduleExplanationRule(), EksPublicEndpointExplanationRule(), TagOnlyExplanationRule(), GenericExplanationRule())


def default_remediation_rules() -> tuple[RemediationRule, ...]:
    return (SafeReconciliationRule(),)


def readable_resource_type(resource_type: str) -> str:
    labels = {
        "security_group": "AWS Security Group",
        "s3_bucket": "AWS S3 Bucket",
        "instance": "AWS EC2 Instance",
        "vpc": "AWS VPC",
        "subnet": "AWS Subnet",
        "internet_gateway": "AWS Internet Gateway",
        "route_table": "AWS Route Table",
        "network_acl": "AWS Network ACL",
        "iam_role": "AWS IAM Role",
        "iam_instance_profile": "AWS IAM Instance Profile",
        "route53_hosted_zone": "AWS Route 53 Hosted Zone",
        "route53_record": "AWS Route 53 Record",
        "nat_gateway": "AWS NAT Gateway",
        "application_load_balancer": "AWS Application Load Balancer",
        "target_group": "AWS Load Balancer Target Group",
        "load_balancer_listener": "AWS Load Balancer Listener",
        "load_balancer_listener_rule": "AWS Load Balancer Listener Rule",
        "rds_db_instance": "AWS RDS DB Instance",
        "ecs_cluster": "AWS ECS Cluster",
        "ecs_capacity_provider": "AWS ECS Capacity Provider",
        "ecs_task_definition": "AWS ECS Task Definition",
        "ecs_service": "AWS ECS Service",
        "cloudwatch_log_group": "AWS CloudWatch Log Group",
        "lambda_function": "AWS Lambda Function",
        "eventbridge_scheduled_rule": "AWS EventBridge Scheduled Rule",
        "eks_cluster": "AWS EKS Cluster",
        "eks_managed_node_group": "AWS EKS Managed Node Group",
    }
    return labels.get(resource_type, f"AWS {resource_type.replace('_', ' ').title()}")
