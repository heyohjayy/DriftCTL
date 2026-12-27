<h1 align="center">
  <img src="assets/driftctl-logo.svg" alt="DriftCTL" width="244">
</h1>

<p align="center"><strong>Infrastructure Drift Control Platform</strong></p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11 or later"></a>
  <a href="https://www.terraform.io/"><img src="https://img.shields.io/badge/Terraform-State-7B42BC?logo=terraform&logoColor=white" alt="Terraform state"></a>
  <a href="https://aws.amazon.com/"><img src="https://img.shields.io/badge/AWS-Read--only%20collection-232F3E?logo=amazonaws&logoColor=white" alt="Read-only AWS collection"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL--3.0-D22128" alt="GNU Affero General Public License v3.0"></a>
  <a href="NOTICE"><img src="https://img.shields.io/badge/Copyright-2026%20heyohjayy-5E2CA5" alt="DriftCTL copyright notice"></a>
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/Contributions-Welcome-2EA44F" alt="Contributions welcome"></a>
</p>

<p align="center"><strong>Find differences between Terraform state and AWS without changing your infrastructure.</strong></p>

DriftCTL is a read-only scanner for AWS. It compares what Terraform recorded in the selected workspace with the settings AWS reports now. A difference between them is called drift.

Suppose someone changes a security group in AWS to allow access to port 22 from any IPv4 address. DriftCTL shows the expected and current rules, rates the risk as critical and suggests what to review.

## Core features

| Capability | What DriftCTL does |
| --- | --- |
| Compare resources | Reports a resource as `missing` when only the selected state contains it, or `unmanaged` when only the AWS inventory contains it. A `modified` resource matches on both sides but differs in a supported setting. |
| Assess risk | Rates each finding as `minor`, `moderate`, `severe` or `critical`. Shows `NOT ASSESSED` when it cannot determine an impact. |
| Review changes | Shows the expected and current values for each difference and recommends a next step. DriftCTL never applies changes or edits Terraform state. |
| Save evidence | Writes a Markdown report and appends one JSON event per line to an audit log. Linked hashes help detect changes to the retained events. |
| Limit the comparison | Filters Terraform and AWS resources separately. Repeat `--tag KEY=VALUE` with `driftctl scan` to require all the specified tags. |

Each finding depends on your selected workspace and filters. Another Terraform project can manage a resource marked `unmanaged`. A changed tag can leave a resource on only one side of the comparison.

## How DriftCTL is used

| To do this | Start here |
| --- | --- |
| Try the sample without an AWS account | [Compare two local files](docs/USAGE.md#6-choose-your-first-scan) or [run the sample in GitHub Actions](docs/GITHUB_ACTIONS.md#1-run-a-dry-scan-with-github-actions). |
| Scan your own AWS environment | Follow the [quick start](#quick-start) on Windows, macOS or Linux. |
| Test live AWS scans and Slack alerts | Follow the [GitHub Actions lab](docs/GITHUB_ACTIONS.md#2-scan-the-live-aws-lab). The six-hour schedule is off. Manual scans remain available. |

The [live workflow](.github/workflows/aws-lab-scan.yml) reads a specific Terraform state file in S3. It queries only the recorded virtual private cloud (VPC) and security group in Ireland (`eu-west-1`). It cannot discover other resources in the account.

In your own repository, [prepare the workflow](docs/GITHUB_ACTIONS.md#3g-prepare-the-workflow-files) and [test Slack delivery](docs/GITHUB_ACTIONS.md#step-7-send-a-live-aws-result-to-slack) before [enabling a schedule](docs/GITHUB_ACTIONS.md#step-8-monitor-the-aws-lab-every-six-hours). The current workflow sends clean confirmations as well as drift and failure alerts on scheduled runs. See the [tested results](docs/VALIDATION.md#scheduled-aws-scans-and-slack-delivery).

## What a scan covers

A local live scan reads the selected workspace with `terraform show -json`. It compares supported settings with AWS. Edits to `.tf` files alone do not change the recorded state. The local scanner never runs `terraform init`, `terraform plan`, `terraform apply` or `terraform refresh`.

| Area | Supported examples and limits |
| --- | --- |
| Networking | The primary IPv4 range and tags of each VPC, subnets, internet and NAT gateways, route tables, network access control lists and security groups. |
| Compute | EC2 instances, ECS clusters, capacity providers, task definitions and services, and EKS clusters and managed node groups. DriftCTL excludes individual EC2 instances managed by Auto Scaling. |
| Storage and databases | S3 bucket encryption and public access settings, and RDS DB instances. Aurora clusters are outside the comparison. |
| Access and DNS | IAM roles, attached and inline role policies, instance profiles, Route 53 hosted zones and records. |
| Load balancing | Application Load Balancers, target groups, listeners and listener rules. DriftCTL excludes Network and Gateway Load Balancers, target registration and runtime health. |
| Functions, schedules and logs | Lambda function settings, scheduled EventBridge rules and targets on the default event bus, and CloudWatch log groups. |

<details>
<summary>Which security rules does DriftCTL evaluate?</summary>

DriftCTL rates findings after it compares the two inventories. A resource that matches Terraform state can still have unsafe settings.

- For security groups, DriftCTL compares inline rules and the separate Terraform resources `aws_vpc_security_group_ingress_rule` and `aws_vpc_security_group_egress_rule`. The parent group must appear in the same state. The older `aws_security_group_rule` resource is unsupported.
- The critical security group rule looks for inbound access from any IPv4 address (`0.0.0.0/0`). It covers port 22 (SSH), port 3389 (RDP), all ports or all protocols. This rule does not evaluate the IPv6 equivalent (`::/0`).
- DriftCTL rates a finding as severe if a modified or unmanaged RDS instance allows public access. It also rates loss of expected storage encryption or deletion protection as severe.

See the [severity rules](src/driftctl/severity_rules.py) and the [controlled validation guide](docs/VALIDATION.md) for examples.

</details>

## Quick walkthrough video

Follow the [Linux walkthrough](docs/LINUX_USAGE.md) to install DriftCTL with `pipx`, scan a temporary AWS environment and remove it. The quick start below uses your existing Terraform project.

[![Watch the DriftCTL quick walkthrough video](docs/assets/driftctl-video-thumbnail.png)](https://drive.google.com/file/d/1U6NtNz159ifVqohTmNyWy6fPstm8255j/view?usp=sharing)

## Quick start

Use an existing Terraform project with resources already in AWS. To try DriftCTL without a project, choose [the offline demo or the disposable AWS example](docs/USAGE.md#6-choose-your-first-scan).

> [!WARNING]
> Start in a non-production environment. Keep reports and audit logs private. They can contain resource names, account details and security settings.

### 1. Install the tools

Follow the [installation guide](docs/USAGE.md#3-install-required-tools) for Python 3.11 or later, `pipx`, Terraform and the AWS CLI. Skip tools you already use. The offline example requires only Python and `pipx`.

<details>
<summary>Install pipx on Ubuntu or Debian</summary>

In Bash, paste this block as one command.

```bash
sudo apt update && \
sudo apt install -y python3 python3-venv pipx && \
pipx ensurepath && \
export PATH="$HOME/.local/bin:$PATH"
```

The last line makes `pipx` available in the current terminal. The `ensurepath` command updates the path for future sessions.

</details>

### 2. Install DriftCTL

In PowerShell, Bash or Zsh, run these commands one at a time. The first installs [`drift-control` from PyPI](https://pypi.org/project/drift-control/) in an isolated Python environment.

```shell
pipx install drift-control
driftctl --help
```

Look for `init` and `scan` in the help output. Contributors can also [install from source](docs/USAGE.md#install-from-source-optional).

### 3. Connect a read-only AWS profile

A live scan reads two sources. Make sure that your terminal can access both.

| Source | Required access |
| --- | --- |
| AWS resources | Use a dedicated AWS profile with the [inventory policy](infra/iam/driftctl-read-only-policy.json). DriftCTL uses the profile you select for the scan. |
| Terraform state | Terraform uses its own configuration and credentials. If you use remote state, arrange read access to the correct backend and workspace. The inventory policy does not grant [access to the state object in S3](https://developer.hashicorp.com/terraform/language/backend/s3#permissions-required). |

> [!WARNING]
> Do not use administrator credentials for scanning. Keep the identity that applies Terraform separate. Tag filters limit the comparison. Some AWS calls read resources before filtering, so use AWS permissions to control access.

Replace `driftctl-readonly` with your approved profile name throughout this guide. If you already use a read-only profile, skip setup and run the identity command below.

<details>
<summary>Set up a read-only identity and profile</summary>

1. Ask your AWS administrator to create a policy from [the inventory policy file](infra/iam/driftctl-read-only-policy.json).
2. Assign it to a dedicated scanning role, IAM Identity Center permission set or IAM user.
3. Use your organization's [approved sign-in method](docs/USAGE.md#5-prepare-aws-read-only-access). Prefer [temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).

If your organization uses IAM Identity Center, get the access portal URL and single sign-on (SSO) Region. Run this command to [configure the profile](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html).

```shell
aws configure sso --profile driftctl-readonly
```

Follow the prompts to select the assigned account and read-only role. For the default AWS Region, select the Region that contains your resources.

Run this command to sign in with the profile.

```shell
aws sso login --profile driftctl-readonly
```

If your account requires IAM user access keys, follow [option B under AWS credentials](docs/USAGE.md#choose-an-aws-cli-credential-method). Pause screen sharing and recording before you enter credentials. Never put credentials in Git, screenshots or `driftctl.toml`.

</details>

Run this command to see which AWS identity the scanner will use.

```shell
aws sts get-caller-identity --profile driftctl-readonly
```

Make sure that `Account` matches the intended account and `Arn` identifies the assigned role or user. If either differs, stop and correct the profile.

### 4. Select the correct Terraform workspace

Open a terminal in the root of your initialized Terraform project. Run these commands one at a time.

```shell
terraform workspace show
terraform state list
```

Make sure that the workspace and resource list match what you intend to scan. If either command fails or the list is empty, stop. Review the project directory, workspace and state access.

Run the block for your shell to test the same state read that DriftCTL uses. The commands discard [JSON output that can contain secrets](https://developer.hashicorp.com/terraform/cli/commands/show).

In PowerShell, run this block.

```powershell
terraform show -json | Out-Null
$LASTEXITCODE
```

In Bash or Zsh, run this block instead.

```bash
terraform show -json > /dev/null
echo $?
```

Expect `0`. If Terraform returns another value, resolve the error before scanning.

### 5. Configure the scan

If `driftctl.toml` already exists in the project directory, review its profile, Region, tags and output paths. Then skip to step 6.

Otherwise, run this command once from the project directory.

```shell
driftctl init
```

Enter the read-only AWS profile, AWS Region and an optional tag such as `Environment=dev`. Leave the tag blank to compare all supported resources in scope. Look for `Created driftctl.toml`. The file stores the profile name without credentials.

### 6. Run the scan and read the result

From the directory that contains `driftctl.toml`, run this command.

```shell
driftctl scan
```

Look for `Scan complete` in the terminal. With the default paths, open `driftctl-output/live-report.md` and `driftctl-output/events.jsonl`. Match the report's scan ID to the latest `scan` event in the log.

- Compare `Expected` and `Live` with the resources you intended to scan. Review `Collection Diagnostics` for skipped resources and unsupported Terraform types.
- If either count is unexpectedly zero, stop and investigate. A tag that matches nothing can produce `No drift detected` with zero resources. Review the tag, account, Region and workspace.
- If the report lists findings, review the values and recommendations before acting.

By default, a completed scan returns `0` for no findings or `2` for drift. A scan failure returns `1`. Invalid arguments can also return `2` before a scan starts. See [Read the results](docs/USAGE.md#7-read-the-results) for severity thresholds and error handling.

## Learn more

| Guide | What it covers |
| --- | --- |
| [Usage guide](docs/USAGE.md) | Run the offline example, create a temporary AWS example or scan an existing project. |
| [Linux walkthrough](docs/LINUX_USAGE.md) | Install DriftCTL on Ubuntu or Debian and try the temporary AWS example with separate operator and scanner profiles. |
| [GitHub Actions guide](docs/GITHUB_ACTIONS.md) | Run sample scans, set up the live AWS lab and send Slack notifications. |
| [Architecture](docs/ARCHITECTURE.md) | See how DriftCTL collects, matches and compares resources and records each finding. |
| [Validation guide](docs/VALIDATION.md) | Test controlled changes in a dedicated account, restore settings and remove the lab. |
| [Evidence index](docs/screenshots/README.md) | Compare your results with screenshots from local scans, GitHub Actions and Slack. |
| [Terraform infrastructure](infra/terraform/README.md) | Choose a Terraform project and review the resources it creates. |
| [Read-only inventory policy](infra/iam/driftctl-read-only-policy.json) | Review local scanner permissions. The GitHub Actions lab uses a [separate read-only policy](docs/GITHUB_ACTIONS.md#3c-create-the-read-only-policy). |
| [Contributing](CONTRIBUTING.md) | Set up a source checkout, run the tests and prepare a pull request. |
| [Changelog](docs/CHANGELOG.md) | Find release dates and changes since the latest release. |

See the [license](LICENSE) and [copyright notice](NOTICE) for the terms that apply to DriftCTL. Modified versions offered to users over a network must provide their corresponding source code under the same license.
