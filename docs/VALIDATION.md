# Controlled validation lab and evidence guide

Run the offline tests without AWS. Use a dedicated AWS test account for live tests. The [evidence index](screenshots/README.md) groups the original screenshots by task.

| Goal | Where to start |
| --- | --- |
| Scan your own Terraform project | [Usage guide](USAGE.md#6-choose-your-first-scan), option C |
| Try a VPC and a security group with local state | [Usage guide](USAGE.md#6-choose-your-first-scan), option B, or the [Linux walkthrough](LINUX_USAGE.md) |
| Test the same two resource types through GitHub Actions and S3 | [Live AWS lab](GITHUB_ACTIONS.md#2-scan-the-live-aws-lab) |
| Reproduce the tests in this guide | [Install the prerequisites](#before-you-start) and [choose the tests](#choose-the-tests) that match your lab |

> [!WARNING]
> Use a dedicated non-production environment. The operator creates resources, makes temporary changes and restores the original settings. Some tests can interrupt traffic or incur charges.
>
> Run DriftCTL with a separate read-only identity. DriftCTL reads Terraform state and AWS settings. It never applies changes or edits state.

## What you will do

1. [Clone the repository](#1-clone-the-repository).
2. [Create a Python environment](#2-create-a-python-environment) and install DriftCTL from source.
3. [Run the automated tests](#3-run-the-test-suite).
4. [Compare two local sample files](#4-run-the-safe-offline-demonstration). You can stop here for an offline test.
5. [Prepare the validation lab](#5-prepare-a-non-production-validation-environment) and record a clean scan.
6. [Test one change at a time](#6-test-controlled-drift-in-the-lab-optional). Restore the original settings after each test.
7. [Remove temporary resources and access](#7-clean-up-the-lab) when you finish.

## Offline GitHub Actions test

In the DriftCTL repository, open [Drift monitor (offline)](https://github.com/heyohjayy/DriftCTL/actions/workflows/drift-monitor.yml).
Pull requests that match the [workflow paths](../.github/workflows/drift-monitor.yml) run six samples. They cover clean, minor, moderate, severe, critical and mixed results.
Open a successful run to download the reports and audit logs.

To test one sample, select **Run workflow** on `main`. You can enable Slack for that run.
Select `failure` to test the alert for an invalid inventory. This sample deliberately fails the run.
Compare the results with the [sample screenshots in step 5](GITHUB_ACTIONS.md#step-5-compare-your-results-with-the-screenshots). To use your own repository, follow the [standalone sample workflow instructions](GITHUB_ACTIONS.md#1-run-a-dry-scan-with-github-actions).

The monitor rejects incomplete or inconsistent evidence.
You can stop after this test. The live lab below requires separate AWS access.

## Scheduled AWS scans and Slack delivery

On December 26, 2026, GitHub started [run #14](https://github.com/heyohjayy/DriftCTL/actions/runs/51952861454) on `main` with the `schedule` event. The read-only scan compared Terraform state in S3 with the lab VPC and security group in Ireland (`eu-west-1`).

The [six-hour schedule](https://github.com/heyohjayy/DriftCTL/blob/986fceb3857a4e85c01654040a315a343799dc88/.github/workflows/aws-lab-scan.yml#L15-L16) requested a 13:17 start in Nigeria, which uses West Africa Time (WAT, UTC+1). GitHub started the run about 57 minutes late. Slack accepted the result 40 seconds after the run started.

| Event | Nigeria (WAT) | UTC | Evidence |
| --- | --- | --- | --- |
| GitHub started the workflow | 14:14:27 | 13:14:27 | [Run #14](https://github.com/heyohjayy/DriftCTL/actions/runs/51952861454) ran on commit `986fceb`. |
| DriftCTL finished the comparison | 14:14:54 | 13:14:54 | The [scan job](https://github.com/heyohjayy/DriftCTL/actions/runs/51952861454/job/160628445752) found 2 expected resources, 2 live resources and 0 findings. |
| Slack accepted the clean notification | 14:15:07 | 13:15:07 | The [notify job](https://github.com/heyohjayy/DriftCTL/actions/runs/51952861454/job/160628614894) logged `Slack confirmed delivery of the live AWS lab notification.` |

[Screenshot 57](screenshots/README.md#57---scheduled-aws-scan-in-slack) shows three later scheduled scans in `#drift-alerts`. Each scan found both expected resources and zero differences.

| Date | GitHub run | Slack accepted the message (WAT) |
| --- | --- | --- |
| December 26, 2026 | [#15](https://github.com/heyohjayy/DriftCTL/actions/runs/52014433793) | [22:56:52](https://github.com/heyohjayy/DriftCTL/actions/runs/52014433793/job/160824311288) |
| December 27, 2026 | [#16](https://github.com/heyohjayy/DriftCTL/actions/runs/52065216896) | [06:52:46](https://github.com/heyohjayy/DriftCTL/actions/runs/52065216896/job/160987345438) |
| December 27, 2026 | [#17](https://github.com/heyohjayy/DriftCTL/actions/runs/52115493862) | [14:27:53](https://github.com/heyohjayy/DriftCTL/actions/runs/52115493862/job/161148205096) |

The six-hour schedule sets requested start times. Both gaps between these Slack messages exceeded seven hours. We [paused the schedule](GITHUB_ACTIONS.md#8d-pause-monitoring) after the tests. [Manual scans](GITHUB_ACTIONS.md#start-a-manual-scan) remain available.

See the [earlier drift alert and recovery tests](screenshots/README.md#54---live-aws-drift-alert-in-slack) and [how to verify a scheduled scan](GITHUB_ACTIONS.md#8c-verify-the-first-scheduled-scan).

## Before you start

For the local offline test, use Git and Python 3.11 or later. Run the commands in PowerShell, Bash or Zsh. Tests 11 to 15 use PowerShell for the AWS commands.

For live tests, add the following tools and access.

- Use Terraform 1.6 or later for the [validation lab](../infra/terraform/live-validation/versions.tf). The separate [GitHub Actions lab](GITHUB_ACTIONS.md#what-you-need-for-live-monitoring) requires Terraform 1.10 or later.
- Install AWS CLI v2.
- Use a dedicated test account with separate operator and scanner identities.

### Install the prerequisites

Skip tools that already work. Install Git and Python first. If you plan to run live tests, install Terraform and the AWS CLI as well.

In Windows PowerShell, run these commands one at a time to install Git and Python.

```powershell
winget install --id Git.Git -e --source winget
```

```powershell
winget install --id Python.Python.3.11 -e --source winget
```

For live tests on Windows, run these commands one at a time.

```powershell
winget install --id Hashicorp.Terraform -e --source winget
```

```powershell
winget install --id Amazon.AWSCLI -e --source winget
```

On macOS, run this command with [Homebrew](https://brew.sh/) to install Git and Python.

```bash
brew install git python
```

For live tests on macOS, run this command as well.

```bash
brew install hashicorp/tap/terraform awscli
```

On Ubuntu or Debian, run this command to install Git, Python and the download tools.

```bash
sudo apt update && sudo apt install -y git python3 python3-venv curl ca-certificates
```

For live tests on Linux, follow [Install Terraform](LINUX_USAGE.md#install-terraform) and [Install the AWS CLI](LINUX_USAGE.md#install-the-aws-cli). Return here before step 2 of that walkthrough. The validation lab uses a source checkout.

Open a new terminal after installation. Run the following commands to display the installed versions. Start with Git, then choose the Python command for your system.

```shell
git --version
```

**Windows PowerShell**

```powershell
py -3 --version
```

**macOS or Linux (Bash/Zsh)**

```bash
python3 --version
```

For a live test, run these two commands in the same terminal on any system.

```shell
terraform version
aws --version
```

Make sure that Python reports version 3.11 or later. If you plan to run live tests, compare the other versions with the requirements above. [Configure AWS access in section 5](#5-prepare-a-non-production-validation-environment) before creating any resources.

## 1. Clone the repository

Open a terminal in the folder where you keep development projects. Run this command to download the repository.

```shell
git clone https://github.com/heyohjayy/DriftCTL.git
```

Run this command to enter the new project directory.

```shell
cd DriftCTL
```

Unless a step says otherwise, run the remaining commands from the `DriftCTL` project folder that you just opened with `cd DriftCTL`.

## 2. Create a Python environment

A virtual environment keeps the project's Python packages separate from other projects. From the repository root, run the block for your operating system.

In Windows PowerShell, run these commands one at a time.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If your device blocks activation, follow your administrator's policy. You can use the virtual environment directly without changing the execution policy. In PowerShell, replace `python` with `.\.venv\Scripts\python.exe` and `driftctl` with `.\.venv\Scripts\driftctl.exe` from the repository root. Use absolute paths when you change directories.

In Bash or Zsh on macOS or Linux, run these commands one at a time.

```bash
python3 -m venv .venv
source .venv/bin/activate
```

From the repository root, run these commands one at a time with the virtual environment's Python interpreter.

```shell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
driftctl --help
```

Look for `init` and `scan`. The `-e` option installs the project in editable mode. Changes to `src/` take effect without another installation. Keep this terminal open for the scans.

Screenshots 01a and 01b show an earlier package name and version. Use the commands above. You can skip the execution policy change shown in the first screenshot.

![PowerShell shows the project virtual environment and the start of the installation.](screenshots/01a-local-environment-setup.png)

![DriftCTL installation in the project environment](screenshots/01b-local-environment-setup.png)

## 3. Run the test suite

In the same terminal, run this command from the repository root. The tests use sample AWS responses and require no AWS credentials.

```shell
python -m pytest
```

Make sure that all tests pass before a live scan. The number of tests can differ from the screenshot.

![Passing automated tests](screenshots/02-tests-passing.png)

## 4. Run the safe offline demonstration

From the root of the DriftCTL repository, run this command in PowerShell, Bash or Zsh. It compares the two sample files locally. You do not need AWS credentials.

```shell
driftctl scan --expected examples/expected.json --live examples/live.json --report reports/offline-drift-report.md --audit audit/offline-events.jsonl
```

Expect 4 resources from the sample Terraform state, 6 from the sample AWS inventory and 7 findings. The sample deliberately includes drift. Expect exit code `2`. The [GitHub Actions samples](GITHUB_ACTIONS.md#what-the-scan-compares) use different files.

### Scan exit codes

An exit code tells the shell how a command ended. Immediately after each scan, run `$LASTEXITCODE` in PowerShell or `echo $?` in Bash or Zsh.

| Exit code | Meaning | What to do |
| --- | --- | --- |
| `0` | No findings, or all findings fell below the selected `--fail-on` level. | Read the counts and findings in the new report. |
| `1` | The scan failed. Possible causes include missing inputs, a collection error or an audit log error. | Resolve the error before you retry. Preserve the original audit log. |
| `2` | A completed scan found drift at or above the selected level. Invalid arguments can also return `2` before a scan starts. | If the terminal shows a usage error, correct the command. Otherwise, match the new report to its audit entry. |

To return `2` only for severe or critical findings on a completed scan, run the full example again.

```shell
driftctl scan --expected examples/expected.json --live examples/live.json --report reports/offline-drift-report.md --audit audit/offline-events.jsonl --fail-on severe
```

Expect `2` again because the sample includes severe and critical findings. The threshold changes the exit code policy. The report still includes all seven findings.

### Read the report and audit log

In PowerShell, run these commands to display the report and the latest scan event.

```powershell
Get-Content -LiteralPath ./reports/offline-drift-report.md
Get-Content -LiteralPath ./audit/offline-events.jsonl | ForEach-Object { $_ | ConvertFrom-Json } | Where-Object { $_.event_type -eq 'scan' } | Select-Object -Last 1
```

In Bash or Zsh, run these commands instead.

```bash
cat reports/offline-drift-report.md
grep -E '"event_type":[[:space:]]*"scan"' audit/offline-events.jsonl | tail -n 1
```

Each run replaces the report and appends events to the audit log. Match the report's `Scan ID` to the latest scan event's `scan_id`. Make sure that the event time matches the run you just started. A failed scan can leave an earlier report in place.

The audit log stores one JSON event per line. Each event contains a hash, a value that helps detect changes. DriftCTL verifies links between events before it appends new ones. It preserves older unlinked logs and records a hash of their original content.

Keep a separate, protected copy of the evidence. The local chain alone cannot prove that someone removed the whole file or its final entries.

| Finding | Meaning within the selected scope |
| --- | --- |
| `missing` | The selected Terraform state contains a resource with no match in the live inventory. |
| `unmanaged` | The live inventory contains a resource with no match in the selected state. Another project or workspace can manage it. |
| `modified` | The resource appears on both sides, but one or more supported settings differ. |

Compare your terminal output with these three parts of the sample scan. Each run generates a new scan ID.

![The offline scan lists four expected resources, six live resources and seven findings.](screenshots/03a-offline-drift-summary.png)

![Offline drift findings, middle section](screenshots/03b-offline-drift-findings-middle.png)

![Offline drift findings, final section](screenshots/03c-offline-drift-findings-end.png)

## 5. Prepare a non-production validation environment

Use this section only for a disposable AWS lab. For routine scans, follow the [usage guide](USAGE.md). For the separate two-resource GitHub Actions lab, follow the [live workflow guide](GITHUB_ACTIONS.md#2-scan-the-live-aws-lab).

### Choose the tests

Start with the [live validation reference](../infra/terraform/live-validation/README.md). Use a dedicated Terraform directory and workspace. Keep state, local variables, credentials, plans, reports and audit logs out of Git.

| Tests | What you need |
| --- | --- |
| 1 to 7 | The reference creates a VPC, subnets, routes, a network access control list, an IAM role and instance profile, and a private Route 53 zone and record. Test 3 needs an extra unattached security group. |
| 8 to 10 | A separate test environment with a load balancer, a database or a NAT gateway for the selected test. We removed those resources after validation. |
| 11 and 12 | The optional Fargate service. Set `enable_ecs_fargate_validation = true` in your local `terraform.tfvars` before planning. Keep `ecs_desired_count = 1`. |
| 13 to 15 | Separate Terraform projects for ECS on EC2, Lambda or EKS. The reference does not create them. |

> [!WARNING]
> Review [Route 53 charges](https://aws.amazon.com/route53/pricing/) before you create the default private hosted zone. Additional services can also incur charges. The optional Fargate task uses a public IP to download its image. Its security group has no inbound rules. [Remove each temporary lab](#7-clean-up-the-lab) as soon as you finish.

### Configure read-only AWS access

Use two separate terminals in the same Terraform project. Keep the DriftCTL Python environment active in the scan terminal. If you change projects, repeat the identity and workspace checks.

| Terminal | Example profile | Purpose |
| --- | --- | --- |
| Operator | `driftctl-terraform-admin` | Create the lab, make approved test changes, restore settings and remove lab resources. |
| Scan | `driftctl-readonly` | Read the inventory and run DriftCTL. |

Replace both example profile names and `eu-west-1` with your assigned values. The operator needs access only to the lab resources. The `driftctl-terraform-admin` profile does not require `AdministratorAccess`.

1. Ask your administrator to attach the [read-only inventory policy](../infra/iam/driftctl-read-only-policy.json) to the scanning role or user.
2. [Configure the AWS profiles](USAGE.md#5-prepare-aws-read-only-access). Prefer [temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html). Use IAM Identity Center only if your organization provides access.
3. If you use remote state, arrange separate access to your [Terraform backend](https://developer.hashicorp.com/terraform/language/backend/s3#permissions-required), the storage location for state. The inventory policy does not grant access to state objects in S3.

> [!WARNING]
> Never add access keys, secret access keys, session tokens, passwords, or other credentials to your repository, an `.env` file, a screenshot, or a chat message. If you take a screenshot of this step for your use, cover the full access-key and secret-key values before saving it.

Start with terminals free of credentials from other accounts. In PowerShell, run this block in the operator terminal.

```powershell
$env:AWS_PROFILE = 'driftctl-terraform-admin'
$env:AWS_REGION = 'eu-west-1'
aws sts get-caller-identity
```

In a separate PowerShell scan terminal, run this block.

```powershell
$env:AWS_PROFILE = 'driftctl-readonly'
$env:AWS_REGION = 'eu-west-1'
aws sts get-caller-identity
```

In Bash or Zsh, run this block in the operator terminal instead.

```bash
export AWS_PROFILE=driftctl-terraform-admin AWS_REGION=eu-west-1
aws sts get-caller-identity
```

In a separate Bash or Zsh scan terminal, run this block.

```bash
export AWS_PROFILE=driftctl-readonly AWS_REGION=eu-west-1
aws sts get-caller-identity
```

Compare the account ID and identity (`Arn`) in each terminal. Both must point to the lab account with the correct, distinct identities. If either identity is wrong or uses root, stop. Review any credentials set directly in the shell or Terraform provider.

The screenshot shows the read-only identity in an earlier lab.

![Read-only AWS profile configuration and verification](screenshots/04a-read-only-profile-verification.png)

The next screenshot shows the additional services that the read-only identity could inspect during tests 8 to 10.

![Read-only access verification for application infrastructure](screenshots/12-application-read-only-access.png)

### Create test infrastructure for a first-time evaluation

For a new lab, open the [reference directory](../infra/terraform/live-validation/) in both terminals. Follow [Choose local values](../infra/terraform/live-validation/README.md#1-choose-local-values) to review or create `terraform.tfvars`. Keep the file private.

Choose a project tag that identifies only this lab. The reference uses `project_tag = "Test"` by default. If you choose another value, replace `Project=Test` throughout this guide, including in the test instructions.

In the operator terminal, run these commands one at a time. Stop if initialization fails or Terraform selects the wrong workspace.

```shell
terraform init -input=false -lockfile=readonly
terraform validate
terraform workspace show
terraform state list
```

Expect successful initialization, a valid configuration and the `default` workspace in this new lab. A new lab can report that no state exists. Continue only if you expected an unused workspace. If you find existing resources, a different backend, an access error or any other failure, stop and investigate.

To see the proposed changes, run this command in the operator terminal.

```shell
terraform plan -input=false
```

For a fresh lab, expect only the planned additions. If the plan includes changes to existing resources or any deletions, stop.

#### Apply the reviewed configuration

If you started in the [Terraform guide](../infra/terraform/live-validation/README.md#3-review-the-plan), keep the same directory, variables and workspace. If you approve the intended changes, run this command in the operator terminal.

```shell
terraform apply
```

Terraform prepares a new plan. Read it again before entering `yes`. If the plan differs, decline the prompt and investigate. Wait for `Apply complete!` before scanning.

### Make sure Terraform can read the lab state

In the scan terminal, run these commands in the same project directory. Compare the workspace and resource addresses with the lab you created.

```shell
terraform workspace show
terraform state list
```

If the list is empty or the wrong project appears, stop. Make sure that the scan terminal can read the applied state. Keep the [JSON output private](https://developer.hashicorp.com/terraform/cli/commands/show) because it can contain sensitive values.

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

Expect `0`. If Terraform fails, resolve the backend or provider error before continuing. DriftCTL runs `terraform show -json` in the selected directory. Terraform uses its own credentials. The DriftCTL `--profile` option selects the identity for AWS inventory reads.

### Run a live scan with the full command

In the scan terminal, run this command from the initialized Terraform directory. The dot after `--terraform-dir` selects that directory. Use your own read-only profile, Region and tag.

```shell
driftctl scan --terraform-dir . --profile driftctl-readonly --region eu-west-1 --tag Project=Test --report driftctl-output/live-report.md --audit driftctl-output/events.jsonl
```

Read the [baseline criteria](#interpret-the-baseline) before making any changes. For the next tests, choose one of the two ways to repeat the same scan.

### Repeat the same scan

For every `driftctl scan` instruction below, use the [full command](#run-a-live-scan-with-the-full-command) or save the settings once. The short command requires a configuration file.

To use the short command, create `driftctl.toml` beside the lab's Terraform files. If the file already exists, review it before editing. Replace the example profile, Region and tag with the values from the full command.

```toml
[scan]
terraform_dir = "."
aws_profile = "driftctl-readonly"
region = "eu-west-1"
tags = ["Project=Test"]
report = "driftctl-output/live-report.md"
audit = "driftctl-output/events.jsonl"
```

DriftCTL resolves the Terraform, report and audit paths relative to `driftctl.toml`. Keep this file free of credentials. The scanner rejects configuration keys that look like secrets.

From the directory that contains `driftctl.toml`, run the short command in your scan terminal.

```shell
driftctl scan
```

Expect the same scope and results as the full command if nothing changed. From another directory, specify the file with `driftctl scan --config "path/to/driftctl.toml"`. Replace the path first.

### Limit a live scan to one environment tag

Use a stable tag such as `Project=Test`. With multiple `--tag` options, every selected tag must match. DriftCTL filters the two inventories separately. If only one side matches, a resource can appear `missing` or `unmanaged`.

Tags limit the comparison. Some AWS calls list resources before filtering, so use IAM permissions to control access. DriftCTL uses the parent hosted zone's tags for Route 53 records. Select the zone in both inventories.

### Interpret the baseline

The baseline is the result before you make a test change. In the scan terminal, open the report from the current run. In PowerShell, run this command.

```powershell
Get-Content -LiteralPath ./driftctl-output/live-report.md
```

In Bash or Zsh, run this command instead.

```bash
cat driftctl-output/live-report.md
```

1. Match the report's scan ID with the latest `scan` event in `driftctl-output/events.jsonl`.
2. Make sure that the active tag, workspace and account match the lab.
3. Compare `Expected` and `Live` with the resources you intend to test. Record both counts.
4. Read `Collection Diagnostics`. Resolve unexplained exclusions or count differences before you continue.
5. Expect `0` findings and `No drift detected`. After each test, make sure that both counts return to the recorded values.

> [!WARNING]
> Stop if either inventory is empty in a populated lab. A tag that matches nothing can return `0` expected, `0` live and `No drift detected`. This result does not establish a clean baseline.

The two-resource GitHub lab expects 2 resources on each side. The larger reference has different counts. Route 53 creates name server (NS) and start of authority (SOA) records at the root of each hosted zone. DriftCTL includes these records in the live count. It skips them when reporting unmanaged resources.

This example shows a baseline with the project tag active.

![Clean scoped live baseline](screenshots/04b-live-baseline-scan.png)

This earlier baseline includes application resources. Compare the counts with your own lab inventory.

![Clean live baseline with application infrastructure](screenshots/13-application-clean-baseline.png)

## 6. Test controlled drift in the lab (optional)

Choose only tests that match your lab. For each test, first establish the [baseline](#interpret-the-baseline) in that project's scan terminal. Run one test at a time.

1. In the operator terminal or console, make sure that the account, Region and resource ID match your lab. Record the original settings.
2. Make only the change described in the test. Do not run `terraform refresh` or `terraform apply` before the comparison.
3. In the scan terminal, [run the same scan](#repeat-the-same-scan) with the same profile, tag and workspace. Expect exit code `2` for a completed scan with drift and no severity threshold.
4. Restore the original settings immediately, even if the scan fails or returns an unexpected result. If restoration fails, stop and contact the lab owner.
5. Read the restored values in AWS. Repeat the scan and compare it with the baseline. If a difference persists, investigate before starting another test.

The screenshots show earlier tests. Your resource names and counts can differ.

### Test 1: Find a small tag change

Change only the `Owner` tag. DriftCTL compares this value after it [matches the VPC](ARCHITECTURE.md#provider-neutral-data-model). Keep the VPC ID and the tags that select the test resources unchanged.

In the VPC console, select the Terraform-managed test VPC with `Project=Test`. Record whether `Owner` exists and its exact value. If it already equals `drift-validation`, skip this test. Otherwise, set the temporary tag below.

```text
Owner=drift-validation
```

Leave the project tag unchanged so that the VPC stays in scope. In the scan terminal, run this command.

```shell
driftctl scan
```

Expect a `minor` networking finding for the modified tag. If `Owner` existed, restore its original value. Otherwise, remove only the `Owner` tag you added. Repeat the scan to confirm the baseline.

![Minor VPC tag drift](screenshots/05-minor-tag-drift.png)

### Test 2: Find a resource Terraform does not manage

This test checks that DriftCTL finds a resource created in AWS that is not listed in Terraform state.

In the VPC console, create a temporary security group in the test VPC. Give it a unique name and the lab tag, such as `Project=Test`. Record its group ID. Leave the group unattached with no inbound rules.

In the scan terminal, run the following command.

```shell
driftctl scan
```

Expect an `unmanaged` networking finding for the new group. Match the group ID and make sure that the group is still unattached. Delete only the group you created. Run the scan again to confirm the baseline.

![Unmanaged in-scope security group](screenshots/06-unmanaged-resource.png)

### Test 3: Find unsafe public SSH access

Use a separate Terraform-managed security group with the lab tag and no inbound rules. The default reference does not create this test group. Skip this test if you have no dedicated group.

Make sure that Terraform lists the group and that no network interface uses it. Keep the group detached throughout the test. Run the baseline scan before editing any rules.

> [!WARNING]
> Use only an unattached security group in a non-production environment. Remove the temporary public SSH rule immediately after the scan, even if the scan fails.

In the AWS console, open the detached test security group's **Inbound rules**. Use these values for the temporary rule.

- Type: `SSH`
- Port: `22`
- Source: `Anywhere-IPv4` (`0.0.0.0/0`)

Save the rule. Immediately run this command in the scan terminal.

```shell
driftctl scan
```

Expect a `critical` finding for public IPv4 SSH access. Remove only the new rule immediately. Make sure that the group has no inbound rules. Run the scan again to confirm the baseline.

![Critical public SSH drift](screenshots/07-critical-security-drift.png)

### Test 4: Find an unsafe private route

The [reference private route table](../infra/terraform/live-validation/networking.tf) has no default route. The public table already routes traffic to an internet gateway. Leave that table unchanged.

> [!WARNING]
> Changing routes can interrupt traffic. Use only a dedicated test VPC with no active workloads.

In the VPC console, select **Route tables**. Make sure that the table ID and subnet associations match the private table. Record the original routes and the test VPC's internet gateway ID.

| Original IPv4 default route | Temporary change | Restore immediately after the scan |
| --- | --- | --- |
| No `0.0.0.0/0` route | Add `0.0.0.0/0` with the lab internet gateway as its target. | Delete only the route you added. |
| `0.0.0.0/0` targets a NAT gateway | Record the NAT gateway ID. Change the existing target to the lab internet gateway. | Set the target back to the exact NAT gateway ID you recorded. |
| Any other target | Skip this test. | Leave all routes unchanged. |

Save the change. Immediately run this command in the scan terminal.

```shell
driftctl scan
```

Expect a `severe` finding for the modified route table. Follow the restoration column even if the command fails. Compare the restored routes with your record. Repeat the scan to confirm the baseline.

![Severe private route drift](screenshots/08-severe-private-route-drift.png)

The application-infrastructure validation below shows the same kind of unsafe route replacement in an environment that uses a NAT gateway for private egress.

### Test 5: Find an IAM policy attachment change

This test checks that DriftCTL detects a managed policy attached manually to a Terraform-managed IAM role.

> [!WARNING]
> Use only an unused test role. The temporary policy grants broad read access. If the role already has this policy, skip the test.

In IAM, select the dedicated Terraform-managed role. Record its current policies. Attach only `arn:aws:iam::aws:policy/ReadOnlyAccess`. Leave the original policies in place.

In the scan terminal, run the following command.

```shell
driftctl scan
```

Expect a `moderate` finding for the modified IAM role. Immediately detach only the policy you added, even if the scan fails. Match the remaining policies to the original list. Run the scan again to confirm the baseline.

![IAM policy attachment drift](screenshots/09-iam-policy-drift.png)

### Test 6: Find a Route 53 record change

This test checks that DriftCTL detects a record value changed outside Terraform.

Open the private lab zone in Route 53. Record the exact value of the Terraform-managed A record. Replace it with an unused private test address. For example, change `10.30.2.10` to `10.30.2.11`.

After Route 53 saves the change, run the following command in the scan terminal.

```shell
driftctl scan
```

Expect a `modified` Route 53 record. Restore the exact address you recorded. Run the scan again to confirm the baseline.

![Route 53 record drift](screenshots/10-route53-record-drift.png)

### Test 7: Confirm the environment is clean again

After restoring the original settings, run this command in the scan terminal.

```shell
driftctl scan
```

Compare the new report with the [original baseline](#interpret-the-baseline). Make sure that the counts match that baseline and the report lists zero findings. Remove the dedicated security group during [cleanup](#7-clean-up-the-lab).

![Clean scan after remediation](screenshots/11-clean-after-remediation.png)

### Application-facing infrastructure validation

Tests 8 to 10 used a separate lab with an Application Load Balancer, an RDS DB instance and a NAT gateway. The current [validation lab](../infra/terraform/live-validation/README.md) omits these resources. Run only the tests that match your environment.

> [!WARNING]
> Use only a dedicated non-production environment. Make temporary changes with the approved operator identity. Never use `driftctl-readonly` to change resources.

### Test 8: Find a target group health-check change

Choose an unused test target group with a health check path set in Terraform. In the EC2 console, open **Target Groups**. Record the group ID and health check path. Temporarily change that path, for example from `/health` to `/ready`.

In the scan terminal, run this command.

```shell
driftctl scan
```

Expect one `moderate` finding for the modified target group. Restore the original health check path. Run the scan again to confirm the baseline.

![Target group health-check drift](screenshots/14-target-group-drift.png)

### Test 9: Find an RDS deletion-protection change

Use only a disposable test database with deletion protection enabled in Terraform and AWS. Make sure that no other changes are pending. [Apply immediately](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ModifyInstance.ApplyImmediately.html) can also apply pending changes.

In RDS, select the test database. Choose **Modify** and disable deletion protection. Review the change summary. If only deletion protection changes, choose **Apply immediately**. Wait until the instance returns to `Available`.

In the scan terminal, run this command.

```shell
driftctl scan
```

Expect a `severe` finding for the modified database. Immediately restore deletion protection, even if the scan fails. Wait for `Available` and make sure that protection is enabled. Run the scan again to confirm the baseline.

![RDS deletion-protection drift](screenshots/15-rds-deletion-protection-drift.png)

### Test 10: Reconfirm NAT route protection

Use this test only if the lab's private default route points to a NAT gateway. Follow the [NAT gateway row in test 4](#test-4-find-an-unsafe-private-route). Expect a `severe` finding when the target changes to the internet gateway.

Restore the recorded NAT gateway ID immediately after the scan, including on failure. Compare the routes with the original list. For the final scan, run the following command.

```shell
driftctl scan
```

Compare the counts with the original baseline. Expect zero findings. The first screenshot shows the changed route. The second shows the result after restoration.

![Private route changed from NAT to internet gateway](screenshots/16-private-nat-route-drift.png)

![Clean scan after application-infrastructure remediation](screenshots/17-application-clean-after-remediation.png)

### ECS on Fargate validation

Use the [optional Fargate resources](../infra/terraform/live-validation/ecs.tf) from section 5. Tests 11 to 15 use PowerShell for AWS commands. Run AWS changes only in the operator terminal. Run `driftctl scan` in the scan terminal.

In the operator terminal, run these commands to identify the cluster and service for your workspace.

```powershell
$cluster = terraform output -raw ecs_cluster_arn
$service = terraform output -raw ecs_service_name
aws ecs describe-services --cluster "$cluster" --services "$service" --profile driftctl-readonly --region eu-west-1 --query "services[].[serviceName,status,desiredCount,runningCount]" --output table
```

If either output is missing or the service is absent, stop. Expect `ACTIVE` and both counts at `1`. In the scan terminal, run `driftctl scan` and [confirm the baseline](#interpret-the-baseline).

![Clean ECS Fargate baseline](screenshots/18-ecs-fargate-clean-baseline.png)

### Test 11: Find a CloudWatch log retention change

In the operator terminal, display the applied log group settings for the [reference project](../infra/terraform/live-validation/ecs.tf).

```powershell
terraform state show 'aws_cloudwatch_log_group.ecs[0]'
```

Read `name` and `retention_in_days`. The [log group definition](../infra/terraform/live-validation/ecs.tf) uses `/driftctl/${var.validation_prefix}/ecs`. Run the following block in the same terminal. When prompted, enter the exact `name` from state, including its leading slash.

```powershell
$logGroup = Read-Host 'Enter the lab log group name from Terraform state'
aws logs describe-log-groups --log-group-name-prefix "$logGroup" --profile driftctl-readonly --region eu-west-1 --query "logGroups[].[logGroupName,retentionInDays]" --output table
```

Compare the exact name, including the leading slash. If the group is absent or either source differs from seven days, stop.

Use a longer period for this test. [CloudWatch can mark older events for deletion](https://docs.aws.amazon.com/AmazonCloudWatchLogs/latest/APIReference/API_PutRetentionPolicy.html) if you shorten retention. In the operator terminal, run this command to set retention to 14 days.

```powershell
aws logs put-retention-policy --log-group-name "$logGroup" --retention-in-days 14 --profile driftctl-terraform-admin --region eu-west-1
```

Repeat the read-only lookup above. When the exact group shows `14`, run `driftctl scan` in the scan terminal. Expect one `modified` CloudWatch log group with `minor` severity for `retention_in_days`.

The earlier test shown here shortened retention from seven days to one. That change produced a `moderate` finding. Use your own group's name and the 14-day example above.

![Earlier CloudWatch test showing seven days in Terraform and one day in AWS](screenshots/19-cloudwatch-log-retention-drift.png)

Even if the scan fails, restore the original seven days in the operator terminal.

```powershell
aws logs put-retention-policy --log-group-name "$logGroup" --retention-in-days 7 --profile driftctl-terraform-admin --region eu-west-1
```

Repeat the read-only lookup. Expect `7` for the same group. Run `driftctl scan` in the scan terminal to confirm the baseline.

### Test 12: Find an ECS desired-count change

Use only the disposable service you identified above. This test stops its task. If the service carries traffic or uses automatic scaling, skip the test.

In the operator terminal, run this command to set the desired count to zero.

```powershell
aws ecs update-service --cluster "$cluster" --service "$service" --desired-count 0 --profile driftctl-terraform-admin --region eu-west-1 --query "service.desiredCount" --output text
```

Expect `0`. Run `driftctl scan` in the scan terminal. Expect one `modified` ECS service with `desired_count` changed from `1` to `0`. The finding reports `HIGH` availability impact.

![ECS service desired-count drift](screenshots/20-ecs-service-desired-count-drift.png)

Even if the scan fails, run this command in the operator terminal to restore the task.

```powershell
aws ecs update-service --cluster "$cluster" --service "$service" --desired-count 1 --profile driftctl-terraform-admin --region eu-west-1 --query "service.desiredCount" --output text
```

Expect `1`. Wait for the service to stabilize, then read its status with the following commands.

```powershell
aws ecs wait services-stable --cluster "$cluster" --services "$service" --profile driftctl-readonly --region eu-west-1
aws ecs describe-services --cluster "$cluster" --services "$service" --profile driftctl-readonly --region eu-west-1 --query "services[].[serviceName,status,desiredCount,runningCount]" --output table
```

Expect `ACTIVE`, one desired task and one running task. If the wait fails or the counts differ, investigate the ECS service events. Otherwise, run `driftctl scan` in the scan terminal to confirm the baseline.

![Clean scan after ECS Fargate remediation](screenshots/21-ecs-fargate-clean-after-remediation.png)

### ECS on EC2 validation

This test compares a custom ECS capacity provider, its Auto Scaling settings, the cluster association, the task definition and service placement. DriftCTL excludes instance health and the Auto Scaling group's desired, minimum and maximum capacity.

Use a separate, temporary ECS test environment. Its Terraform state must include the cluster, capacity provider, association, EC2 task definition and service. The Auto Scaling group can create billable instances. Review the plan and [remove the lab](#7-clean-up-the-lab) after testing.

> [!WARNING]
> Use the approved operator identity for temporary ECS changes. Never use `driftctl-readonly` to change resources.

In the scan terminal, run `driftctl scan` and [record the baseline](#interpret-the-baseline). `Collection Diagnostics` can list EC2 instances excluded because Auto Scaling manages them. DriftCTL still compares the capacity provider.

![Clean ECS-on-EC2 baseline](screenshots/22-ecs-ec2-clean-baseline.png)

### Test 13: Find an ECS capacity-provider scaling change

In the operator terminal, enter the capacity provider name from the dedicated ECS project. Run the following PowerShell commands to record the current settings.

```powershell
$providerName = Read-Host 'Enter the test capacity provider name'
aws ecs describe-capacity-providers --capacity-providers "$providerName" --profile driftctl-readonly --region eu-west-1 --query "capacityProviders[].[name,status,updateStatus,autoScalingGroupProvider]" --output json
```

Make sure that the provider is active and managed scaling is enabled. If Terraform or AWS shows a target other than `100`, skip the test.

In the [ECS console](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/update-capacity-provider-console-v2.html), use the operator identity. Select **Clusters**, the lab cluster and **Infrastructure**. Select the recorded provider and choose **Update**. Under **Scaling policies**, change only **Set target capacity** to `90`. Leave the scaling limits, draining and termination protection unchanged. Choose **Update**.

Repeat the read-only command until `updateStatus` shows `UPDATE_COMPLETE` and `targetCapacity` shows `90`. If the update fails, inspect the live settings before restoring them.

In the scan terminal, run `driftctl scan`. Expect one `modified` ECS capacity provider with `auto_scaling_group_provider` showing the target change from `100` to `90`.

![ECS-on-EC2 capacity-provider scaling drift](screenshots/23-ecs-ec2-capacity-provider-drift.png)

Even if the scan fails, restore **Set target capacity** to `100` in the same console. Repeat the read-only command until the update completes. Compare all provider settings with the original values. Run `driftctl scan` in the scan terminal to confirm the baseline.

![Clean scan after ECS-on-EC2 remediation](screenshots/24-ecs-ec2-clean-after-remediation.png)

### Lambda serverless validation

This test compares a Lambda function's settings, execution role, CloudWatch log group and scheduled EventBridge rule and target on the default event bus. DriftCTL excludes code packages, resource policies and rules without schedules.

Use a separate test project with those resources in Terraform state. Keep the EventBridge schedule disabled so it cannot trigger the function during testing.

> [!WARNING]
> Use the approved operator identity for temporary Lambda changes. Never use `driftctl-readonly` to change resources.

Make sure that the scanning identity has the Lambda and EventBridge permissions in the [inventory policy](../infra/iam/driftctl-read-only-policy.json). Run `driftctl scan` in the scan terminal. [Confirm the baseline](#interpret-the-baseline) before changing the function.

![Clean Lambda baseline](screenshots/25-lambda-clean-baseline.png)

### Test 14: Find a Lambda memory change

Use a dedicated lab function with `memory_size = 128` in Terraform. In the operator terminal, enter its name and read the current settings.

```powershell
$functionName = Read-Host 'Enter the lab Lambda function name'
aws lambda get-function-configuration --function-name "$functionName" --profile driftctl-terraform-admin --region eu-west-1 --query "[FunctionArn,MemorySize,LastUpdateStatus]" --output table
```

Make sure that the function belongs to the lab and has 128 MB of memory. If an update is pending or the function has active callers, skip this test.

In the operator terminal, change only the memory setting.

```powershell
aws lambda update-function-configuration --function-name "$functionName" --memory-size 256 --profile driftctl-terraform-admin --region eu-west-1 --query "MemorySize" --output text
```

Run the following command to wait for the update.

```powershell
aws lambda wait function-updated --function-name "$functionName" --profile driftctl-terraform-admin --region eu-west-1
```

Repeat the function lookup above. If the update failed, inspect the actual memory setting before restoring it. When it shows `256` and `Successful`, run `driftctl scan` in the scan terminal. Expect one `moderate` finding for the modified `memory_size`.

![Lambda memory drift](screenshots/26-lambda-memory-drift.png)

Even if the scan fails, restore the original setting. In the operator terminal, run this command from the Lambda project.

```shell
terraform plan -input=false -out="lambda-serverless-remediate.tfplan"
```

If planning fails, stop and ask the lab owner to restore the original memory setting. Never reuse an older plan. If planning succeeds, display the new plan.

```shell
terraform show -no-color "lambda-serverless-remediate.tfplan"
```

Expect one in-place change to the lab function from 256 MB to 128 MB. Stop if the plan is unreadable, empty or includes anything else. Ask the lab owner to restore the setting separately if necessary.

> [!WARNING]
> [Terraform applies a saved plan without another prompt](https://developer.hashicorp.com/terraform/cli/commands/apply#saved-plan-mode). Run the next command only after you approve the exact change.

```shell
terraform apply "lambda-serverless-remediate.tfplan"
```

Wait for `Apply complete!`. Repeat the function lookup to confirm `128` and `Successful`. In the scan terminal, run `driftctl scan` and compare the results with the original baseline.

![Clean scan after Lambda remediation](screenshots/27-lambda-clean-after-remediation.png)

### EKS managed-node-group validation

This test covers EKS cluster access, encryption and authentication. It also compares managed node group roles, subnets, scaling limits, update settings, labels, taints, remote access, launch template identity and tags.

DriftCTL excludes runtime health, backing Auto Scaling groups, desired node count, add-ons, Fargate profiles, access entries and self-managed nodes.

Use a short-lived EKS lab. The cluster and its managed nodes can incur charges. [Clean up the lab](#7-clean-up-the-lab) immediately after the final scan.

> [!WARNING]
> Use the approved operator identity for temporary EKS changes. Never use `driftctl-readonly` to change resources.

Make sure that the scanning identity has the EKS permissions in the [inventory policy](../infra/iam/driftctl-read-only-policy.json). Run `driftctl scan` in the scan terminal. [Confirm the baseline](#interpret-the-baseline) before changing the node group.

![Clean EKS baseline](screenshots/28-eks-clean-baseline.png)

### Test 15: Find an EKS managed-node-group label change

Use an isolated test node group. A label can affect how Kubernetes places workloads. Make sure that no workload relies on `DriftTest`.

In the operator terminal, enter the lab cluster and node group names. Run the read-only lookup below.

```powershell
$clusterName = Read-Host 'Enter the lab EKS cluster name'
$nodeGroup = Read-Host 'Enter the lab managed node group name'
aws eks describe-nodegroup --cluster-name "$clusterName" --nodegroup-name "$nodeGroup" --profile driftctl-readonly --region eu-west-1 --query "nodegroup.[nodegroupArn,status,labels]" --output json
```

Record the group ID and labels. Expect `ACTIVE`. If `DriftTest` already exists in AWS or Terraform, skip this test.

In the operator terminal, run this command to add the temporary label and capture the update ID.

```powershell
$updateId = aws eks update-nodegroup-config --cluster-name "$clusterName" --nodegroup-name "$nodeGroup" --labels "addOrUpdateLabels={DriftTest=manual}" --profile driftctl-terraform-admin --region eu-west-1 --query "update.id" --output text
```

If the command fails or returns no ID, inspect the group before continuing. Otherwise, run this command until [the update](https://docs.aws.amazon.com/cli/latest/reference/eks/describe-update.html) reports `Successful`.

```powershell
aws eks describe-update --name "$clusterName" --nodegroup-name "$nodeGroup" --update-id "$updateId" --profile driftctl-terraform-admin --region eu-west-1 --query "update.status" --output text
```

Repeat the read-only lookup. If the update failed or stopped, inspect the labels and restore any change. When `DriftTest=manual` appears, run `driftctl scan` in the scan terminal. Expect one `moderate` finding for modified node group `labels`.

![EKS managed-node-group label drift](screenshots/29-eks-node-group-label-drift.png)

Even if the scan fails, restore the original labels. In the operator terminal, run this command from the EKS project.

```shell
terraform plan -input=false -out="eks-remediation.tfplan"
```

If planning fails, stop and ask the lab owner to remove the temporary label. Never reuse an older plan. If planning succeeds, display the new plan.

```shell
terraform show -no-color "eks-remediation.tfplan"
```

Expect one in-place update that removes only `DriftTest` from the lab node group. If the plan is empty, unreadable or changes anything else, stop. Ask the lab owner to remove only the temporary label if necessary.

> [!WARNING]
> Terraform applies a saved plan without another prompt. Run the next command only after you approve the exact change.

```shell
terraform apply "eks-remediation.tfplan"
```

Wait for `Apply complete!`. Repeat the read-only lookup. Expect `ACTIVE` and the original labels. In the scan terminal, run `driftctl scan` and compare the results with the original baseline.

![Clean scan after EKS remediation](screenshots/30-eks-clean-after-remediation.png)

## 7. Clean up the lab

Restore each temporary change even if a test fails. Before removing a lab, save the final report and audit log in a protected location. A new scan replaces the previous report.

### Decide what to keep

- If you used only the offline samples, no AWS cleanup is necessary.
- If you used a shared environment, restore only the changes you made. Leave the shared infrastructure in place.
- If you used the GitHub lab, [pause scheduled scans](GITHUB_ACTIONS.md#8d-pause-monitoring) before removing resources. Wait for active runs to finish. Pausing a workflow leaves the AWS resources in place.

### Remove a disposable Terraform lab

> [!WARNING]
> Use this procedure only for a dedicated lab that you intend to remove completely. A [destroy plan](https://developer.hashicorp.com/terraform/cli/commands/destroy) covers the entire selected workspace.
>
> The [reference hosted zone](../infra/terraform/live-validation/route53.tf) sets `force_destroy = true`. Removing the zone can also delete records created outside Terraform. Inspect the zone in Route 53 first. Stop if it contains records that anyone needs.

In the operator terminal, open the Terraform directory used to create this lab. Run these commands one at a time.

```shell
aws sts get-caller-identity
terraform workspace show
terraform state list
```

Match the account, operator, Region, backend, workspace and resource list to your records. Stop on any error, unexpected resource or empty state. Keep the state and operator permissions until removal succeeds.

To preview removal, run this command.

```shell
terraform plan -destroy -input=false -out="lab-cleanup.tfplan"
```

If planning fails, stop. Otherwise, review the new plan with this command.

```shell
terraform show -no-color "lab-cleanup.tfplan"
```

Compare every deletion with the disposable lab inventory. If any action is unexpected, stop. Never apply an old plan or use a shared workspace for this cleanup.

> [!WARNING]
> The following command deletes the resources in the saved plan without another prompt. Run it only after you approve every deletion.

```shell
terraform apply "lab-cleanup.tfplan"
```

After Terraform reports successful removal, run this command in the same workspace.

```shell
terraform state list
```

Expect no remaining managed resources. If any remain or the command fails, investigate before removing credentials or state. In AWS, make sure that the test resources are gone. Look for manually created resources, retained snapshots and log groups that Terraform did not manage.

### Retire temporary access

1. Remove only the temporary IAM policies, access keys and GitHub permissions created for this lab. Keep shared identities and providers intact.
2. If you used S3, keep the private state bucket until all dependent labs are gone. Follow your retention requirements for state versions. Retire the bucket only if it belongs exclusively to this lab and you have approval.
3. Close the temporary terminal sessions. Keep state, plans, local variables and private evidence out of Git.
4. Review AWS billing for remaining lab charges.

## Troubleshooting

| Issue | Solution |
| --- | --- |
| `driftctl` is not recognized | From the repository root, [activate the virtual environment and install DriftCTL](#2-create-a-python-environment) for your shell. |
| AWS credentials cannot be found | Repeat the [identity checks](#configure-read-only-aws-access) in the correct terminal. Renew expired sessions. |
| `Saved plan is stale` | Discard the stale plan. Create and review a new plan against the current state. |
| Terraform state cannot be read | [Test state access privately](#make-sure-terraform-can-read-the-lab-state). Review the directory, backend, workspace and state credentials. Do not print or share raw JSON state. |
| The scan requires a directory, region, report or audit path | [Supply all inputs](#run-a-live-scan-with-the-full-command) or run the short command beside a complete `driftctl.toml`. |
| A resource is missing from a scoped scan | [Compare the tags](#limit-a-live-scan-to-one-environment-tag) on each side. For a Route 53 record, inspect the parent zone. |
| The report shows zero resources or unexpected counts | Stop the test. Review the [baseline criteria](#interpret-the-baseline), selected account, workspace, Region, tags and diagnostics. Resolve any gaps before accepting a clean result. |
| A service is missing from the inventory | Review collection diagnostics and the [read-only policy](../infra/iam/driftctl-read-only-policy.json). Ask your administrator to review the relevant read permissions. |
| A command returns `2` without a new report | Look for an argument error. Follow the [exit code guide](#scan-exit-codes) before treating the result as drift. |

> [!NOTE]
> If Windows Application Control blocks `driftctl.exe`, follow your organization's policy. For an approved source checkout, review [the Windows development script](../scripts/Enable-WindowsDevCli.ps1). It creates a command launcher in the project's virtual environment. It leaves Windows security policy, AWS and Terraform unchanged.
