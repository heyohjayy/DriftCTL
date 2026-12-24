"""Read the two Terraform-managed AWS lab resources. Never print raw scan inputs."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from uuid import UUID

import boto3

from driftctl.audit import verify_audit_log, write_audit_log
from driftctl.models import ScanResult
from driftctl.reporting import render_markdown

REGION = "eu-west-1"
KEY = "development/terraform.tfstate"
SCHEMA = Path(__file__).resolve().parents[1] / "infra/terraform/aws-lab-scan"


def read_state(s3, bucket: str, account: str, directory: Path) -> dict:
    """Download only the approved key. Terraform reads a local snapshot without a backend."""
    state = directory / "lab.tfstate"
    response = s3.get_object(Bucket=bucket, Key=KEY, ExpectedBucketOwner=account)
    with closing(response["Body"]) as body, state.open("xb") as target:
        shutil.copyfileobj(body, target)
    # Neither stdout nor error messages from Terraform belong in the public run log.
    result = subprocess.run(
        ["terraform", f"-chdir={SCHEMA}", "show", "-json", str(state)],
        capture_output=True, timeout=90,
    )
    if result.returncode:
        for pattern, reason in (
            (b"checksum", "provider checksum mismatch"),
            (b"schema", "provider schema unavailable"),
            (b"version", "incompatible Terraform version"),
            (b"state file", "invalid state file"),
        ):
            if pattern in result.stderr.lower():
                print(f"Terraform show: {reason}.")
                break
        raise ValueError("Terraform show failed")
    return json.loads(result.stdout)


def lab_ids(expected: dict) -> tuple[str, str]:
    root = expected["values"]["root_module"]
    resources = root["resources"]
    if root.get("child_modules") or len(resources) != 2:
        raise ValueError("Unexpected Terraform project")
    by_type = {}
    for resource in resources:
        kind = resource["type"]
        values = resource["values"]
        if (resource["mode"] != "managed" or resource["address"] != f"{kind}.driftctl_example"
                or values["tags"]["Project"] != "DriftCTLExample"):
            raise ValueError("Unexpected lab resource")
        by_type[kind] = values
    vpc = by_type["aws_vpc"]
    group = by_type["aws_security_group"]
    if (not re.fullmatch(r"vpc-[0-9a-f]+", vpc["id"])
            or not re.fullmatch(r"sg-[0-9a-f]+", group["id"])
            or group["vpc_id"] != vpc["id"]
            or vpc["tags"]["Name"] != "driftctl-example-vpc"
            or group["name"] != "driftctl-example-closed-sg"):
        raise ValueError("Unexpected lab network")
    return vpc["id"], group["id"]


def live_inventory(ec2, vpc_id: str, group_id: str) -> dict:
    # Filter by ID so that a changed tag remains visible. A successful empty
    # response means missing infrastructure. API errors must stop the scan.
    vpcs = ec2.describe_vpcs(Filters=[{"Name": "vpc-id", "Values": [vpc_id]}])
    groups = ec2.describe_security_groups(Filters=[{"Name": "group-id", "Values": [group_id]}])
    for page, key, field, wanted in (
        (vpcs, "Vpcs", "VpcId", vpc_id),
        (groups, "SecurityGroups", "GroupId", group_id),
    ):
        if page.get("NextToken") or [row[field] for row in page[key]] not in ([], [wanted]):
            raise ValueError("Unexpected EC2 response")
    return {"Vpcs": vpcs["Vpcs"], "SecurityGroups": groups["SecurityGroups"]}


def scan(directory: Path, expected: dict, live: dict) -> int:
    # The standard AWS collector also queries unrelated services. Feed the CLI
    # the actual AWS responses instead, using its existing inventory adapters.
    (directory / "expected.json").write_text(json.dumps(expected), encoding="utf-8")
    (directory / "live.json").write_text(json.dumps(live), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-I", "-m", "driftctl.cli", "scan",
         "--expected", "expected.json", "--live", "live.json",
         "--report", "report.md", "--audit", "events.jsonl"],
        cwd=directory, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90,
    )
    return result.returncode


def verify(directory: Path, code: int, live_count: int) -> int:
    """Accept drift only with matching evidence. Only a clean scan can publish files."""
    if code not in (0, 2):
        raise ValueError("Scan failed")
    audit = directory / "events.jsonl"
    verify_audit_log(audit)
    events = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    report = (directory / "report.md").read_text(encoding="utf-8")
    first = events[0]
    scan_id = first["scan_id"]
    count = sum(e["event_type"] == "finding" for e in events)
    if (first["event_type"] != "scan" or first["expected_count"] != 2
            or first["live_count"] != live_count or first["finding_count"] != count
            or first["diagnostic_count"] or len(events) != 1 + count * 3
            or code != (2 if count else 0) or str(UUID(scan_id)) != scan_id
            or f"| `{scan_id}` | 2 | {live_count} | {count} |" not in report
            or any(e["scan_id"] != scan_id or e.get("audit_schema") != "driftctl.audit.v1" for e in events)):
        raise ValueError("Inconsistent evidence")
    if not count:
        clean = ScanResult(scan_id, first["timestamp"], 2, 2, ())
        if live_count != 2 or report != render_markdown(clean):
            raise ValueError("Invalid clean report")
        # Rebuild the allowed clean event and compare every field before upload.
        reference = directory / "clean-reference.jsonl"
        write_audit_log(reference, clean)
        if reference.read_bytes() != audit.read_bytes():
            raise ValueError("Unexpected data in clean audit")
    return count


def main() -> int:
    stage = "verify the AWS role"
    try:
        session = boto3.Session(region_name=REGION)
        account = os.environ["EXPECTED_ACCOUNT"]
        role = f"arn:aws:sts::{account}:assumed-role/DriftCTL-GitHubActions-ReadOnly/DriftCTL-{os.environ['GITHUB_RUN_ID']}"
        if session.client("sts").get_caller_identity()["Arn"] != role:
            raise ValueError("Unexpected role")
        temp = Path(os.environ["RUNNER_TEMP"])
        with tempfile.TemporaryDirectory(dir=temp) as tmp:
            directory = Path(tmp)
            stage = "read the S3 object and convert the Terraform state"
            expected = read_state(session.client("s3"), os.environ["STATE_BUCKET"], account, directory)
            stage = "identify the two lab resources in Terraform state"
            ids = lab_ids(expected)
            stage = "read the lab VPC and security group in Ireland"
            live = live_inventory(session.client("ec2"), *ids)
            live_count = len(live["Vpcs"]) + len(live["SecurityGroups"])
            stage = "run DriftCTL and verify the report and audit log"
            code = scan(directory, expected, live)
            count = verify(directory, code, live_count)
            if count == 0:
                stage = "prepare clean evidence"
                destination = temp / "clean-evidence"
                destination.mkdir(mode=0o700)
                for name in ("report.md", "events.jsonl"):
                    shutil.copyfile(directory / name, destination / name)
        stage = "write the scan summary"
        outcome = "drift detected" if count else "clean"
        summary = (
            f"## Live AWS lab scan: {outcome}\n\n"
            f"Ireland (eu-west-1) | Expected: 2 | Live: {live_count} | Findings: {count}\n\n"
            "DriftCTL verified the report and audit log. "
            + ("Detailed findings stay private." if count else "The download contains report.md and events.jsonl.")
        )
        print(summary)
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            print(summary, file=file)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            print("result=drift" if count else "result=clean", file=file)
            print(f"live_count={live_count}", file=file)
            print(f"finding_count={count}", file=file)
        return 0
    except Exception as error:
        # Exception strings may contain credentials, resource metadata or state.
        print(f"::error::Could not {stage} ({type(error).__name__}).")
        return 1


if __name__ == "__main__":
    sys.exit(main())
