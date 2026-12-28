# DriftCTL Linux walkthrough

Use this walkthrough on Ubuntu or Debian to test DriftCTL in a non-production AWS account. Terraform creates a virtual private cloud (VPC) and a closed security group. DriftCTL compares them with local Terraform state. The example creates no compute instance, NAT gateway, load balancer or public IP address. Remove both resources in step 8.

This is [option B in the usage guide](USAGE.md#6-choose-your-first-scan). It uses local state. For a test without AWS, choose option A in that guide. For scheduled scans, use the separate [GitHub Actions lab](GITHUB_ACTIONS.md#2-scan-the-live-aws-lab) with S3 state.

> [!WARNING]
> Keep credentials, Terraform state, saved plans, reports and audit logs private. Never use root or administrator credentials for the DriftCTL scan.

## What you need

- Ask your administrator for two identities in the same AWS account. The operator manages the test network. The scanner reads the AWS inventory.
- Ask your administrator for two identities in the same AWS account. The operator manages the test network. The scanner reads AWS inventory.
- Choose a Region. The example uses Ireland (`eu-west-1`). If you use another Region, replace it throughout the walkthrough.
- Keep the example in a new directory outside existing projects. Stay in that directory until cleanup succeeds.

The profile names below are examples. Replace them throughout the guide with your assigned names. Run each block in the specified terminal. Stop on errors.

## 1. Install the required tools

Use the scan terminal for installation. Run each block separately and stop if a command fails. Skip any tool that already works.

Run these commands to install Python and [pipx](https://pipx.pypa.io/latest/installation/).

```bash
sudo apt update && sudo apt install -y python3 python3-venv pipx curl ca-certificates
```

Run these commands to make `pipx` available and see both versions.

```bash
pipx ensurepath
export PATH="$HOME/.local/bin:$PATH"
python3 --version
pipx --version
```

Use Python 3.11 or later. If your distribution provides an older Python, install a supported version before continuing. For an offline scan, skip the AWS tools and [install DriftCTL](USAGE.md#4-install-driftctl).

### Install Terraform

If you already have Terraform 1.6 or later, skip to the AWS CLI. Otherwise, follow the steps below for a new installation. If your administrator already manages the HashiCorp repository, use that installation instead.

Run this block to download the signing key to a temporary directory and display its fingerprint.

```bash
sudo apt install -y gpg lsb-release &&
keydir=$(mktemp -d) &&
curl -fsSL https://apt.releases.hashicorp.com/gpg -o "$keydir/hashicorp.asc" &&
gpg --show-keys --fingerprint "$keydir/hashicorp.asc"
```

Compare the full fingerprint with the one under **Debian and Ubuntu** on [HashiCorp's package page](https://apt.releases.hashicorp.com/index.html). If it differs, stop.

After the fingerprints match, run this block in the same terminal to add the repository and install Terraform.

```bash
gpg --dearmor -o "$keydir/hashicorp.gpg" "$keydir/hashicorp.asc" &&
sudo install -m 0644 "$keydir/hashicorp.gpg" /usr/share/keyrings/hashicorp-archive-keyring.gpg &&
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list &&
sudo apt update && sudo apt install -y terraform
```

### Install the AWS CLI

If you already use AWS CLI v2, skip the installer. Otherwise, run this block to download the [AWS CLI installer](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) for your user account.

```bash
awsdir=$(mktemp -d) &&
curl -fsSL https://awscli.amazonaws.com/v2/install.sh -o "$awsdir/install.sh"
```

Review `install.sh` in the temporary directory. If you approve it, run this command in the same terminal.

```bash
bash "$awsdir/install.sh"
```

Run these commands to see the installed versions.

```bash
terraform version
aws --version
```

Expect Terraform 1.6 or later and `aws-cli/2`. If either command fails, resolve the installation or path error before continuing.

Open a fresh operator terminal after installation. In that terminal, run the following block so it can also find the AWS CLI.

```bash
export PATH="$HOME/.local/bin:$PATH"
aws --version
```

Make sure that it shows the same AWS CLI version as the scan terminal.

## 2. Install DriftCTL

In the scan terminal, run this block to install DriftCTL in an isolated Python environment. If you already installed it, run only `driftctl --help`.

```bash
pipx ensurepath && \
export PATH="$HOME/.local/bin:$PATH" && \
pipx install --python python3 drift-control && \
driftctl --help
```

Look for `init` and `scan`. If `driftctl` is missing, run `pipx list` and reopen the terminal. Wait until step 7 to run the live scan.

## 3. Create the dedicated read-only AWS identity

If you already have read-only access for DriftCTL, skip to [step 4](#4-configure-aws-cli-profiles).

Ask your administrator to grant the [inventory policy](../infra/iam/driftctl-read-only-policy.json) to the scanning role, IAM Identity Center permission set or dedicated user. Prefer [temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html). You do not need to create an IAM user if you already use a role.

For a customer-managed policy, open **IAM** → **Policies** → **Create policy** → **JSON**. Replace the editor contents with the JSON below. Select **Next**, enter `DriftCTLReadOnly` and select **Create policy**. Assign it to the scanning identity only.

The general collector queries several AWS services. A tag limits the comparison, but some calls read resources before filtering. Use AWS permissions to control access. This policy does not grant Terraform provisioning or S3 state access.

<details>
<summary>Copy the read-only inventory policy for the local scanner</summary>

This is the same file as [`examples/live-usage/driftctl-read-only-policy.json`](../examples/live-usage/driftctl-read-only-policy.json). It contains read-only AWS inventory permissions only.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DescribeEc2Inventory",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeSecurityGroups",
        "ec2:DescribeVpcs",
        "ec2:DescribeSubnets",
        "ec2:DescribeInternetGateways",
        "ec2:DescribeNatGateways",
        "ec2:DescribeRouteTables",
        "ec2:DescribeNetworkAcls"
      ],
      "Resource": "*"
    },
    {
      "Sid": "DescribeApplicationLoadBalancing",
      "Effect": "Allow",
      "Action": [
        "elasticloadbalancing:DescribeListeners",
        "elasticloadbalancing:DescribeLoadBalancers",
        "elasticloadbalancing:DescribeRules",
        "elasticloadbalancing:DescribeTags",
        "elasticloadbalancing:DescribeTargetGroups"
      ],
      "Resource": "*"
    },
    {
      "Sid": "DescribeRdsInventory",
      "Effect": "Allow",
      "Action": [
        "rds:DescribeDBInstances",
        "rds:ListTagsForResource"
      ],
      "Resource": "*"
    },
    {
      "Sid": "DescribeEcsInventory",
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeCapacityProviders",
        "ecs:DescribeClusters",
        "ecs:DescribeServices",
        "ecs:DescribeTaskDefinition",
        "ecs:ListClusters",
        "ecs:ListServices",
        "ecs:ListTagsForResource",
        "ecs:ListTaskDefinitions"
      ],
      "Resource": "*"
    },
    {
      "Sid": "DescribeCloudWatchLogsInventory",
      "Effect": "Allow",
      "Action": [
        "logs:DescribeLogGroups",
        "logs:ListTagsForResource"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ReadLambdaInventory",
      "Effect": "Allow",
      "Action": [
        "lambda:GetFunctionConcurrency",
        "lambda:ListFunctions",
        "lambda:ListTags"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ReadEventBridgeInventory",
      "Effect": "Allow",
      "Action": [
        "events:ListRules",
        "events:ListTagsForResource",
        "events:ListTargetsByRule"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ReadEksInventory",
      "Effect": "Allow",
      "Action": [
        "eks:DescribeCluster",
        "eks:DescribeNodegroup",
        "eks:ListClusters",
        "eks:ListNodegroups"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ReadIamIdentityInventory",
      "Effect": "Allow",
      "Action": [
        "iam:GetInstanceProfile",
        "iam:GetRole",
        "iam:GetRolePolicy",
        "iam:ListAttachedRolePolicies",
        "iam:ListInstanceProfiles",
        "iam:ListInstanceProfileTags",
        "iam:ListRolePolicies",
        "iam:ListRoles",
        "iam:ListRoleTags"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ReadRoute53Inventory",
      "Effect": "Allow",
      "Action": [
        "route53:ListHostedZones",
        "route53:ListResourceRecordSets",
        "route53:ListTagsForResource"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ListS3Buckets",
      "Effect": "Allow",
      "Action": "s3:ListAllMyBuckets",
      "Resource": "*"
    },
    {
      "Sid": "ReadS3BucketControls",
      "Effect": "Allow",
      "Action": [
        "s3:GetEncryptionConfiguration",
        "s3:GetBucketPublicAccessBlock",
        "s3:GetBucketTagging"
      ],
      "Resource": "arn:aws:s3:::*"
    }
  ]
}
```

</details>

## 4. Configure AWS CLI profiles

| Terminal | Example profile | Permission |
| --- | --- | --- |
| Scan | `driftctl-readonly` | Read inventory through the policy in step 3. |
| Operator | `driftctl-terraform-admin` | Create, read, tag and remove the VPC and security group. The operator must also be able to set VPC attributes and remove default outbound rules. |

The operator role only needs permission for the lab. Its example name does not require the `AdministratorAccess` policy. For this network in Ireland, see the [lab network policy](GITHUB_ACTIONS.md#give-the-lab-operator-access). This local example uses no S3 bucket.

### Sign in with temporary credentials

If both profiles already work, go to [Compare the two identities](#compare-the-two-identities). For a different approved sign-in method, follow the [AWS profile instructions](USAGE.md#choose-an-aws-cli-credential-method).

For [IAM Identity Center](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html), get the access portal URL and SSO Region from your administrator. Run the configuration command once for each new profile. Run the login command again when that session expires.

In the scan terminal, run these commands. Select the assigned read-only role.

```bash
aws configure sso --profile driftctl-readonly
aws sso login --profile driftctl-readonly
```

In the operator terminal, run these commands. Select the lab operator role in the same account.

```bash
aws configure sso --profile driftctl-terraform-admin
aws sso login --profile driftctl-terraform-admin
```

Use the SSO Region for sign-in and `eu-west-1` for the lab resources. Finish each browser prompt before continuing.

### Compare the two identities

In the scan terminal, run this command.

```bash
aws sts get-caller-identity --profile driftctl-readonly
```

In the operator terminal, run this block. The second command uses the profile selected for Terraform.

```bash
export AWS_PROFILE="driftctl-terraform-admin"
aws sts get-caller-identity
```

Make sure that both `Account` values match. Compare each `Arn` with the assigned role or user. Different session names for the same role do not provide separate permissions. Stop if either identity is unexpected.

Keep the operator terminal open for steps 5 and 8. Never export the operator profile in the scan terminal.

## 5. Create the disposable Terraform example

In the operator terminal, run the block below to create a new directory. If it exists, stop and choose a new path in both terminals.

```bash
mkdir "$HOME/driftctl-live-example" && cd "$HOME/driftctl-live-example" && pwd
```

Make sure that the displayed path is the new directory. Choose one method below to create `main.tf`. Option B downloads the file.

<details>
<summary>Option A. Copy the Terraform file manually</summary>

Create `main.tf` in `~/driftctl-live-example`. Copy the [Terraform example](../examples/live-usage/driftctl-example-security-group.tf) below into the file and save it. The plan command selects Ireland (`eu-west-1`) instead of the file's default Region.

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

variable "aws_region" {
  description = "AWS Region in which to create this disposable DriftCTL example."
  type        = string
  default     = "us-east-1"
}

provider "aws" {
  region = var.aws_region
}

# This isolated VPC and unattached security group have no hourly AWS charge.
# Keep the security group closed: it has no ingress or egress rules.
resource "aws_vpc" "driftctl_example" {
  cidr_block           = "10.254.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name    = "driftctl-example-vpc"
    Project = "DriftCTLExample"
    Purpose = "read-only-drift-scan-demo"
  }
}

resource "aws_security_group" "driftctl_example" {
  name                   = "driftctl-example-closed-sg"
  description            = "Closed, unattached security group for a DriftCTL example"
  vpc_id                 = aws_vpc.driftctl_example.id
  revoke_rules_on_delete = true
  ingress                = []
  egress                 = []

  tags = {
    Name    = "driftctl-example-closed-sg"
    Project = "DriftCTLExample"
    Purpose = "read-only-drift-scan-demo"
  }
}

output "driftctl_example_vpc_id" {
  value = aws_vpc.driftctl_example.id
}

output "driftctl_example_security_group_id" {
  value = aws_security_group.driftctl_example.id
}
```

</details>

<details>
<summary>Option B. Download the versioned Terraform example (recommended)</summary>

Run this command in the operator terminal to download the versioned example. If you used option A, skip this command.

```bash
curl -fsSLo ./main.tf https://raw.githubusercontent.com/heyohjayy/DriftCTL/v1.2.1/examples/live-usage/driftctl-example-security-group.tf
```

</details>

Review `main.tf` and make sure that the directory contains no other Terraform configuration. Keep the local state for cleanup.

In the operator terminal, run these commands one at a time.

```bash
terraform init
terraform validate
terraform workspace show
```

Look for successful initialization, a valid configuration and the `default` workspace. If Terraform asks to migrate state, stop. These steps assume a new project.

Run these commands to save and inspect the plan. The Region flag overrides the file's `us-east-1` default.

```bash
terraform plan -var="aws_region=eu-west-1" -out=driftctl-live-example.tfplan
terraform show -no-color driftctl-live-example.tfplan
```

Look for `2 to add, 0 to change, 0 to destroy`. The plan must contain only `aws_vpc.driftctl_example` and `aws_security_group.driftctl_example`.

> [!WARNING]
> [Applying the saved plan](https://developer.hashicorp.com/terraform/cli/commands/apply#saved-plan-mode) creates resources without another prompt. Stop if the plan includes anything unexpected.

If you approve both additions, run this command in the operator terminal.

```bash
terraform apply driftctl-live-example.tfplan
```

Expect `2 added, 0 changed, 0 destroyed`. Record the VPC and security group IDs for cleanup. If Terraform reports `Saved plan is stale`, generate and review a new plan. If creation fails, inspect the state for partial changes.

## 6. Configure DriftCTL for the example

In the scan terminal, run this block to open the same directory and inspect the local state.

```bash
cd "$HOME/driftctl-live-example" &&
terraform workspace show &&
terraform state list
```

Expect `default` and the two resource addresses from step 5. If either is missing, stop.

Run this block to make sure that Terraform can read the state without displaying [sensitive JSON](https://developer.hashicorp.com/terraform/cli/commands/show).

```bash
terraform show -json > /dev/null
echo $?
```

Expect `0`. If you see another number, resolve the Terraform error before continuing.

Run this command once in the scan terminal. Keep `Project=DriftCTLExample` so the filter matches the tags in `main.tf`.

```bash
driftctl init --profile driftctl-readonly --region eu-west-1 --tag Project=DriftCTLExample
```

Look for `Created driftctl.toml`. The file stores your profile name, Region, tag and output paths. It contains no credentials.

## 7. Run the read-only scan

In the scan terminal, run these commands to scan and display the exit code.

```bash
driftctl scan
echo $?
```

For a fresh example with no other matching resources, look for `2` in both the Expected and Live columns. The Findings column and the exit code must both show `0`. If both resource counts are zero, review the tag, Region, profile and workspace.

Open `driftctl-output/live-report.md` and `driftctl-output/events.jsonl`. Match the report's scan ID to the latest `scan` event. Review `Collection Diagnostics` when present. See [Read the results](USAGE.md#7-read-the-results) for other outcomes.

## 8. Destroy the disposable example

Return to the operator terminal even if the scan failed. If you closed it, repeat the [operator identity check](#compare-the-two-identities) first.

Run this block to identify the account and workspace used for removal.

```bash
cd "$HOME/driftctl-live-example" &&
aws sts get-caller-identity &&
terraform workspace show &&
terraform state list &&
terraform output
```

Match the account, operator, workspace, addresses and IDs to step 5. If the state is missing or unfamiliar, stop. Never use a shared workspace for this cleanup.

Run these commands to save and inspect the removal plan.

```bash
terraform plan -destroy -var="aws_region=eu-west-1" -out=driftctl-live-example-destroy.tfplan
terraform show -no-color driftctl-live-example-destroy.tfplan
```

Expect `0 to add, 0 to change, 2 to destroy`. Compare both IDs with your records.

> [!WARNING]
> The next command deletes the listed resources without another prompt. Stop if the plan includes anything except the example VPC and security group.

If you approve both removals, run this command in the operator terminal.

```bash
terraform apply driftctl-live-example-destroy.tfplan
```

After Terraform reports two removals, run this command.

```bash
terraform state list
```

Expect an empty list. Make sure that both resources are gone in AWS. If anything remains, keep the state and investigate before retiring access.

In the operator terminal, run this command to clear the profile selection.

```bash
unset AWS_PROFILE
```

Clearing the variable leaves saved profiles and sessions in place. Retire temporary permissions with your administrator. Keep local evidence and state backups private.

## Scan your own environment

Use [option C in the usage guide](USAGE.md#6-choose-your-first-scan) for your own Terraform directory. Select the correct account, workspace, Region and tags. The sample's `Project=DriftCTLExample` filter can exclude your real resources.
