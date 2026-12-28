"""Review affected IAM permissions in both managed and unmanaged roles."""

import json

import pytest

from driftctl.adapters.boto3_snapshots import adapt_boto3_inventory
from driftctl.adapters.terraform_state import adapt_terraform_state
from driftctl.detector import detect_drift
from driftctl.models import ScanResult, Severity
from driftctl.reporting import render_markdown
from driftctl.severity_rules import classify_finding, default_rules


def _role(managed, statement, *, trust=False, multiple=False):
    policy = {"Statement": [statement] if multiple else statement}
    role = {"RoleName": "app"}
    if trust:
        role["AssumeRolePolicyDocument"] = policy
    else:
        role["InlinePolicies"] = [{"name": "access", "document": policy}]
    live = adapt_boto3_inventory({"IamRoles": [role]})
    expected = adapt_boto3_inventory({"IamRoles": [{"RoleName": "app"}]}) if managed else []
    finding, = detect_drift(expected, live)
    return classify_finding(finding, default_rules())


@pytest.mark.parametrize("managed", [True, False])
@pytest.mark.parametrize("multiple", [True, False])
@pytest.mark.parametrize("array", [True, False])
def test_service_wildcards_are_not_administrator_access(managed, multiple, array):
    action, resource = "s3:*", "arn:aws:s3:::example/*"
    statement = {"Effect": "Allow", "Action": [action] if array else action,
                 "Resource": [resource] if array else resource}
    assert _role(managed, statement, multiple=multiple).severity is Severity.MODERATE


@pytest.mark.parametrize("managed", [True, False])
@pytest.mark.parametrize("multiple", [True, False])
def test_global_permissions_and_open_trust_still_trigger_warnings(managed, multiple):
    admin = {"Effect": "Allow", "Action": "*", "Resource": ["*"]}
    trust = {"Effect": "Allow", "Principal": {"AWS": ["*"]}, "Action": "sts:AssumeRole"}
    assert _role(managed, admin, multiple=multiple).severity is Severity.CRITICAL
    assert _role(managed, trust, trust=True, multiple=multiple).severity is Severity.SEVERE


@pytest.mark.parametrize("managed", [True, False])
@pytest.mark.parametrize("trust", [True, False])
def test_conditional_permission_needs_review_instead_of_unrestricted_warning(managed, trust):
    condition = {"StringEquals": {"aws:PrincipalOrgID": "o-example"}}
    statement = {"Effect": "Allow", "Condition": condition}
    if trust:
        statement.update(Principal="*", Action=["sts:AssumeRole"])
    else:
        statement.update(Action="*", Resource="*")
    finding = _role(managed, statement, trust=trust, multiple=True)
    assert finding.severity is Severity.MODERATE
    report = render_markdown(ScanResult("test", "today", int(managed), 1, (finding,))).lower()
    assert "condition" in finding.severity_reason.lower() and "review" in finding.severity_reason.lower()
    assert "review" in report and "condition" in report and "unrestricted" not in report


def test_equivalent_single_statement_and_array_forms_do_not_drift():
    single = {"Effect": "Allow", "Principal": {"AWS": "*"}, "Action": "sts:AssumeRole"}
    multiple = {"Effect": "Allow", "Principal": {"AWS": ["*"]}, "Action": ["sts:AssumeRole"]}
    role = {"type": "aws_iam_role", "mode": "managed", "name": "app",
            "values": {"name": "app", "assume_role_policy": json.dumps({"Statement": single})}}
    expected = adapt_terraform_state({"values": {"root_module": {"resources": [role]}}})
    live = adapt_boto3_inventory({"IamRoles": [
        {"RoleName": "app", "AssumeRolePolicyDocument": {"Statement": [multiple]}},
    ]})
    assert not detect_drift(expected, live)


@pytest.mark.parametrize("managed", [True, False])
def test_single_trust_statement_and_mixed_conditions(managed):
    trust = {"Effect": "Allow", "Action": ["sts:AssumeRole"], "Principal": "*"}
    assert _role(managed, trust, trust=True).severity is Severity.SEVERE
    assert _role(managed, {**trust, "Effect": "Deny"}, trust=True).severity is Severity.MODERATE

    limited = {**trust, "Condition": {"StringEquals": {"aws:PrincipalOrgID": "o-example"}}}
    assert _role(managed, [limited, trust], trust=True).severity is Severity.SEVERE


@pytest.mark.parametrize("managed", [True, False])
def test_scoped_resource_with_global_action_is_not_admin(managed):
    grants = {"Effect": "Allow", "Action": "*", "Resource": "arn:aws:s3:::example/*"}
    assert _role(managed, grants, multiple=True).severity is Severity.MODERATE


def test_customer_policy_with_an_administrator_name_is_not_an_aws_grant():
    live = adapt_boto3_inventory({"IamRoles": [{
        "RoleName": "app",
        "ManagedPolicyArns": ["arn:aws:iam::123456789012:policy/AdministratorAccess"],
    }]})
    finding, = detect_drift([], live)
    assert classify_finding(finding, default_rules()).severity is Severity.MODERATE
