# DriftCTL usage guide

Install [`drift-control`](https://pypi.org/project/drift-control/) on your computer with `pipx`. This gives you the `driftctl` command. You can use all three scan options without cloning the DriftCTL repository.

| Goal | Follow these steps |
| --- | --- |
| Try the CLI with sample files | [Install Python and `pipx`](#3-install-required-tools), then [install DriftCTL](#4-install-driftctl). Go to [section 6](#6-choose-your-first-scan), option A. |
| Try a small live AWS example | Follow sections 3 to 5, then [section 6](#6-choose-your-first-scan), option B. |
| Scan your existing AWS environment | Follow sections 3 to 5, then [section 6](#6-choose-your-first-scan), option C. |
| Run an offline sample in GitHub Actions | Use the [sample workflow](GITHUB_ACTIONS.md#1-run-a-dry-scan-with-github-actions). You need no local installation. |
| Run a live AWS lab scan in GitHub Actions | Follow the [two-resource S3 lab](GITHUB_ACTIONS.md#2-scan-the-live-aws-lab). It has a separate read-only role. |

> [!TIP]
> For Ubuntu or Debian, the [Linux walkthrough](LINUX_USAGE.md) covers installation, two AWS profiles and a disposable example.

A live scan compares the last recorded Terraform state with AWS. The offline example uses two sample files. DriftCTL writes a Markdown report and an audit log with one JSON event per line (JSONL). It never applies changes or edits Terraform state.

> [!WARNING]
> Start with a non-production environment. A scan is read-only, but its report can reveal infrastructure names, IDs, networking details, and security configuration. Treat reports and audit logs as sensitive operational evidence.

> [!NOTE]
> The [validation guide](VALIDATION.md) covers controlled tests in a separate lab. Use the [evidence index](screenshots/README.md) to compare results without creating that lab.

## Contents

1. [What you need](#1-what-you-need)
2. [Command reference](#2-command-reference)
3. [Install required tools](#3-install-required-tools)
4. [Install DriftCTL](#4-install-driftctl)
5. [Prepare AWS read-only access](#5-prepare-aws-read-only-access)
6. [Choose your first scan](#6-choose-your-first-scan)
7. [Read the results](#7-read-the-results)
8. [Run future scans](#8-run-future-scans)
9. [Troubleshooting](#9-troubleshooting)

## 1. What you need

| Requirement | Why it is needed | Offline demo | Your live scan |
| --- | --- | --- | --- |
| `pipx` | Installs the DriftCTL command in an isolated environment. | Yes | Yes |
| Git | Required only to clone the source for development. | Optional | Optional |
| Python 3.11 or later | Runs DriftCTL. | Yes | Yes |
| Terraform CLI | Reads state with `terraform show -json`. Use a version compatible with your project. Option B requires 1.6 or later. | No | Yes |
| AWS CLI v2 | Configures and identifies your AWS profile. | No | Yes |
| An AWS credential method | Lets the AWS CLI use a dedicated read-only identity. | No | Yes |
| A Terraform directory with applied state | Supplies expected infrastructure configuration. | No | Yes |

For option B, prepare separate identities for the operator and scanner. The example creates its own local state. For option C, use the project directory and workspace where your team manages the resources.

> [!IMPORTANT]
> DriftCTL requires readable state. It never runs `terraform init`, `plan`, `apply`, `refresh` or `destroy`. Follow the [state read test](#confirm-terraform-can-read-the-applied-state) before scanning your own project. Keep [Terraform JSON](https://developer.hashicorp.com/terraform/cli/commands/show) private because it can contain secrets.

## 2. Command reference

| Command | Purpose | When to use it |
| --- | --- | --- |
| `driftctl init` | Interactively creates a non-secret `driftctl.toml` in the current Terraform directory. | First live scan. |
| `driftctl scan` | Scans using `driftctl.toml` in the current Terraform directory. | Normal, repeatable live use. |
| `driftctl scan --expected <file> --live <file> --report <path> --audit <path>` | Compares two local sample files without AWS. | Offline example. |
| `driftctl scan --terraform-dir <path> --profile <profile> --region <region> --report <path> --audit <path>` | Supplies live-scan options directly. | One-off scans or testing configuration before saving it. |
| `driftctl scan --config <file>` | Loads a specific configuration. Paths in that file start at its directory. | Run a scan from another directory. |
| `driftctl scan --fail-on severe` | On a completed scan, returns `2` for severe or critical findings. | Limit the exit code to the selected severity or higher. |
| `terraform workspace show` and `terraform state list` | Display the active workspace and recorded resources. | Before a live scan. |
| `aws sts get-caller-identity --profile <profile>` | Confirms a selected AWS identity is available. | Before a first live scan or while troubleshooting credentials. |

> [!NOTE]
> Angle-bracket values such as `<profile>` and `<path>` are placeholders. Replace each with the matching path, AWS profile, Region, or file on your system.

## 3. Install required tools

For an offline scan, install Python 3.11 or later and `pipx`. For a live scan, also install Terraform and the AWS CLI. Skip tools that already work. Use an administrator-approved install method on managed devices.

<details>
<summary>Windows</summary>

Open PowerShell with Windows Package Manager (`winget`) available. If you need Python, run this command.

```powershell
winget install --id Python.Python.3.11 -e --source winget
```

Reopen PowerShell. Run these commands to install `pipx` and add its tools to your path.

```powershell
py -3 -m pip install --user pipx
```

```powershell
py -3 -m pipx ensurepath
```

Reopen PowerShell again. For a live scan, run these commands to install Terraform and the AWS CLI.

```powershell
winget install --id Hashicorp.Terraform -e --source winget
```

```powershell
winget install --id Amazon.AWSCLI -e --source winget
```

</details>

<details>
<summary>macOS</summary>

Open Terminal with [Homebrew](https://brew.sh/) installed. Run these commands to install Python and `pipx`.

```bash
brew install python
```

```bash
brew install pipx
```

For a live scan, run these commands to install Terraform and the AWS CLI.

```bash
brew install hashicorp/tap/terraform
```

```bash
brew install awscli
```

</details>

<details>
<summary>Linux (Ubuntu or Debian)</summary>

Use [step 1 of the Linux walkthrough](LINUX_USAGE.md#1-install-the-required-tools). It includes the package installation and signing key instructions. For the offline example, stop after the Python and `pipx` version commands. Return here to continue.

</details>

### Verify the tools

Open a new terminal. Run the Python version command for your operating system.

**Windows PowerShell**

```powershell
py -3 --version
```

**macOS or Linux (Bash/Zsh)**

```bash
python3 --version
```

Use Python 3.11 or later. If you have an older version, install a supported release before continuing.

On any system, run this command to make sure that `pipx` is available.

```shell
pipx --version
```

For live scans only, run these commands in the same terminal.

```shell
terraform version
aws --version
```

Look for your project's Terraform version and `aws-cli/2`. If a command fails, fix the installation or path before continuing.

## 4. Install DriftCTL

If you already installed DriftCTL, run `pipx list` to see the version. To update it, run `pipx upgrade drift-control`.

For a new installation, run the block for your operating system. Both blocks install `drift-control` from PyPI.

**Windows PowerShell**

```powershell
pipx install drift-control
driftctl --help
```

**macOS or Linux (Bash/Zsh)**

```bash
pipx ensurepath && \
export PATH="$HOME/.local/bin:$PATH" && \
pipx install --python python3 drift-control && \
driftctl --help
```

`pipx` keeps DriftCTL and its Python dependencies isolated from your Terraform project. Look for `init` and `scan` in the help output. For the offline example, skip to [section 6, option A](#6-choose-your-first-scan).

### Install from source (optional)

For development, follow [CONTRIBUTING.md](../CONTRIBUTING.md). In the repository root, activate your Python 3.11 or later virtual environment. Then run this command.

```shell
python -m pip install -e ".[dev]"
```

Run `driftctl --help` in that environment. Look for `init` and `scan`.

## 5. Prepare AWS read-only access

Skip this section for the offline example. For live scans, replace `driftctl-readonly` throughout this guide with your approved scanning profile.

| Access | Who uses it | How to prepare it |
| --- | --- | --- |
| AWS inventory | DriftCTL | Ask your administrator to grant the [inventory policy](../infra/iam/driftctl-read-only-policy.json) to a dedicated role, permission set or user. The [example policy](../examples/live-usage/driftctl-read-only-policy.json) is identical. |
| Terraform state | Terraform | Use an initialized project and a readable workspace. For remote state, arrange [backend access](https://developer.hashicorp.com/terraform/language/backend/s3#permissions-required) separately. The inventory policy cannot read S3 state objects. |
| Creating and removing the example | Terraform operator, option B only | Use a separate profile for the lab network. The operator needs permission to create, read, tag and remove the VPC and security group. |

> [!WARNING]
> Never scan with root or administrator credentials. Prefer [temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html). Use separate terminals for provisioning and scanning. If AWS keys already exist in your environment, open a clean session before choosing profiles.

A local scan queries multiple services even when you specify tags. It includes regional services and account-wide services such as IAM and Route 53. Some calls list resources before filtering. Use AWS permissions to restrict access. The [GitHub lab role](GITHUB_ACTIONS.md#3c-create-the-read-only-policy) cannot run this general inventory scan.

### Choose an AWS CLI credential method

Choose one method. If your read-only profile already works, go to option C. Use IAM Identity Center only if your organization provides it.

<details>
<summary>Option A. IAM Identity Center (SSO) when your organization provides it</summary>

Ask your administrator for the access portal URL, the single sign-on (SSO) Region and a read-only assignment. The portal URL often looks like `https://d-xxxxxxxxxx.awsapps.com/start`.

Run this command to [configure the SSO profile](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html).

```powershell
aws configure sso --profile driftctl-readonly
```

Use this table to answer the prompts.

| AWS CLI prompt | What to enter |
| --- | --- |
| `SSO session name` | A local label such as `driftctl-sso`. It does not create an AWS resource. |
| `SSO start URL` | Paste your organization's AWS access portal URL. |
| `SSO region` | The Region where your organization enabled IAM Identity Center. This can differ from the Region that holds your infrastructure. |
| `SSO registration scopes` | Press Enter to accept `sso:account:access` unless your administrator gives a different value. |
| Account and role | Select the account and dedicated read-only role or permission set assigned to you. |
| CLI default client Region | Select the Region containing the infrastructure you want DriftCTL to scan. |
| CLI default output format | Press Enter for the default, or choose `json`. |

Run this command to start or renew your session. Complete the browser sign-in when prompted.

```powershell
aws sso login --profile driftctl-readonly
```

</details>

<details>
<summary>Option B. Dedicated IAM user profile when access keys are required</summary>

Use this only when your account uses programmatic IAM-user credentials and your organization permits access keys.

Pause screen sharing and recording before you create or enter access keys. The AWS CLI masks saved keys in the prompt. Your terminal can display a new key as you type or paste it.

Use your administrator's approved process to obtain credentials for the dedicated read-only user. Never create access keys for the root user.

Run this command locally to set up the profile. The AWS CLI stores the keys on this computer. Protect the shared credentials file.

```bash
aws configure --profile driftctl-readonly
```

Use this table to answer the prompts.

| AWS CLI prompt | What to enter |
| --- | --- |
| `AWS Access Key ID [None]:` | The access key ID you just created for the dedicated read-only IAM user. |
| `AWS Secret Access Key [None]:` | The secret access key that belongs to this access key ID. |
| `Default region name [None]:` | The AWS Region containing the Terraform-managed infrastructure you will scan. |
| `Default output format [None]:` | `json`, or press Enter for the AWS CLI default. |

Keep credentials out of Git, chat, screen recordings and `driftctl.toml`. When the test ends, follow your organization's process to retire temporary access.

</details>

<details>
<summary>Option C. Existing approved profile or assumed role</summary>

Use the existing read-only profile name in the command below and in `driftctl.toml`. For a profile that assumes a role, make sure that the target role has inventory access.

If your administrator requires `--role-arn`, pass it with a live `driftctl scan` command. The source profile needs [permission to assume the role](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_permissions-to-switch.html). The target role must trust that identity. The profile test below identifies the source unless the profile itself assumes the role.

</details>

In the scan terminal, run this command to see the account and identity for your profile.

```powershell
aws sts get-caller-identity --profile driftctl-readonly
```

Make sure that `Account` matches the intended account and `Arn` identifies your approved user or role. If either differs, stop. A successful identity lookup alone cannot prove inventory or state access.

The scanner's `--profile` selects the AWS inventory identity. Terraform reads state using its own backend configuration and credentials. Repeat the identity test in the terminal where you will scan, including an integrated terminal in VS Code.

## 6. Choose your first scan

Choose one path. Expand only the option you need. Run commands one at a time unless the instructions say to run a whole block. Stop if a step fails.

<details>
<summary>Option A. Try DriftCTL without AWS</summary>

Run the block for your operating system in a new terminal. It creates a folder and downloads two samples from release `v1.2.1`. If the folder already exists, choose a new name. You need no AWS account or Terraform project.

**Windows PowerShell**

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $demo = Join-Path $HOME 'driftctl-offline'
    New-Item -ItemType Directory -Path $demo | Out-Null
    Set-Location -LiteralPath $demo
    Invoke-WebRequest -Uri "https://raw.githubusercontent.com/heyohjayy/DriftCTL/v1.2.1/examples/expected.json" -OutFile expected.json
    Invoke-WebRequest -Uri "https://raw.githubusercontent.com/heyohjayy/DriftCTL/v1.2.1/examples/live.json" -OutFile live.json
}
```

**macOS or Linux (Bash/Zsh)**

```bash
mkdir ~/driftctl-offline && cd ~/driftctl-offline && \
curl -fsSLo expected.json https://raw.githubusercontent.com/heyohjayy/DriftCTL/v1.2.1/examples/expected.json && \
curl -fsSLo live.json https://raw.githubusercontent.com/heyohjayy/DriftCTL/v1.2.1/examples/live.json
```

**All three systems**

If a download failed, stop and fix it before continuing. In the folder that contains both files, run the following command.

```shell
driftctl scan --expected expected.json --live live.json --report report.md --audit events.jsonl
```

Look for `Scan complete: 7 finding(s)`. This sample contains deliberate drift. Immediately run `$LASTEXITCODE` in PowerShell or `echo $?` in Bash or Zsh. Expect `2`.

| Expected | Live | Findings | Severity totals |
| --- | --- | --- | --- |
| 4 | 6 | 7 | 2 critical, 4 severe, 1 moderate |

Open `report.md` and `events.jsonl` in the same folder. Match the report's scan ID to the latest `scan` event in the log. Each new run replaces the report and appends events to the log. See [section 7](#7-read-the-results) for help reading the findings.

Compare your output with the [offline screenshots](screenshots/README.md#03a---offline-drift-summary). The [GitHub Actions samples](GITHUB_ACTIONS.md#what-the-scan-compares) use a different inventory with one expected resource.

</details>

<details>
<summary>Option B. Use the included disposable live example</summary>

Use this option to try a live scan in a dedicated test account. Review both sample files before you start.

- [`examples/live-usage/driftctl-example-security-group.tf`](../examples/live-usage/driftctl-example-security-group.tf)
- [`examples/live-usage/driftctl-read-only-policy.json`](../examples/live-usage/driftctl-read-only-policy.json)

Terraform creates one isolated VPC and one closed, unattached security group. It creates no instances, NAT gateways, load balancers or public IP addresses. This example stores state locally. Keep that state until cleanup succeeds. For GitHub Actions, follow the [S3 lab instructions](GITHUB_ACTIONS.md#2-scan-the-live-aws-lab) in a separate directory.

Prepare two identities in the same test account. Replace the example profile names with your assigned names in both terminals.

| Local AWS CLI profile | Identity and purpose |
| --- | --- |
| `driftctl-terraform-admin` | The operator creates and removes the example. The profile needs only lab permissions. For Ireland, see the [network policy](GITHUB_ACTIONS.md#give-the-lab-operator-access). |
| `driftctl-readonly` | The scanner uses the [inventory policy from section 5](#5-prepare-aws-read-only-access). |

Use two fresh terminals without exported AWS access keys. Run Terraform in the operator terminal and DriftCTL in the scan terminal. The [Linux walkthrough](LINUX_USAGE.md#4-configure-aws-cli-profiles) includes profile setup. Use the same Region for every step. This example uses `eu-west-1`.

### Prepare the example

In the operator terminal, run the block for your system. It creates a new directory outside your projects. If the directory exists, stop and choose a new name in both terminals.

Windows PowerShell

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $demo = Join-Path $HOME 'driftctl-live-example'
    New-Item -ItemType Directory -Path $demo | Out-Null
    Set-Location -LiteralPath $demo
    Invoke-WebRequest -Uri "https://raw.githubusercontent.com/heyohjayy/DriftCTL/v1.2.1/examples/live-usage/driftctl-example-security-group.tf" -OutFile main.tf
}
$env:AWS_PROFILE = "driftctl-terraform-admin"
```

macOS or Linux

```bash
mkdir "$HOME/driftctl-live-example" &&
cd "$HOME/driftctl-live-example" &&
curl -fsSLo main.tf https://raw.githubusercontent.com/heyohjayy/DriftCTL/v1.2.1/examples/live-usage/driftctl-example-security-group.tf &&
export AWS_PROFILE="driftctl-terraform-admin"
```

Make sure that the new directory contains only `main.tf`. Review it before running Terraform. Run the next command without a profile flag to see the identity selected in this terminal.

```shell
aws sts get-caller-identity
```

Compare `Account` with the scan identity in section 5. Stop unless the account matches and the ARN identifies your separate operator.

### Create the two resources

In the operator terminal, run these commands one at a time.

```shell
terraform init
terraform validate
terraform workspace show
```

Expect successful initialization, a valid configuration and the `default` workspace. If Terraform requests a state migration, stop. This example assumes a new project.

Run these commands to save and review the plan. Keep plan files private.

```shell
terraform plan -var="aws_region=eu-west-1" -out="driftctl-live-example.tfplan"
terraform show -no-color "driftctl-live-example.tfplan"
```

Expect `2 to add, 0 to change, 0 to destroy`. Look for `aws_vpc.driftctl_example` and `aws_security_group.driftctl_example`. Stop if the plan includes any other action.

> [!WARNING]
> [Applying a saved plan](https://developer.hashicorp.com/terraform/cli/commands/apply#saved-plan-mode) changes AWS without another prompt. Run the following command only after approving both additions.

```shell
terraform apply "driftctl-live-example.tfplan"
```

Look for `2 added, 0 changed, 0 destroyed`. If Terraform reports `Saved plan is stale`, create and review a new plan. Keep the operator terminal open for cleanup.

### Scan the example

In the scan terminal, open the example directory with `Set-Location "$HOME/driftctl-live-example"` in PowerShell or `cd "$HOME/driftctl-live-example"` in Bash or Zsh.

Run these commands to see the workspace and resources.

```shell
terraform workspace show
terraform state list
```

Expect `default` and the two resource addresses from the plan. If they match, run these commands one at a time.

```shell
driftctl init --profile driftctl-readonly --region eu-west-1 --tag Project=DriftCTLExample
driftctl scan
```

Look for `Created driftctl.toml`, then two expected resources, two live resources and zero findings. Review [the report and log](#7-read-the-results). If the counts differ, investigate the identity, Region and tag before accepting the result. Another project can use the same tag.

### Remove the example

Return to the operator terminal even if scanning failed. In the original directory, run these commands again.

```shell
aws sts get-caller-identity
terraform workspace show
terraform state list
```

Make sure that the account, operator, workspace and two resource addresses match the creation step. Stop if the state is empty, unfamiliar or shared.

Run these commands to save and inspect the removal plan.

```shell
terraform plan -destroy -var="aws_region=eu-west-1" -out="driftctl-live-example-destroy.tfplan"
terraform show -no-color "driftctl-live-example-destroy.tfplan"
```

> [!WARNING]
> The next command deletes resources without another prompt. Continue only if the plan removes exactly the two sample resources and changes nothing else.

Run this command to apply the approved removal plan.

```shell
terraform apply "driftctl-live-example-destroy.tfplan"
```

After Terraform reports two removals, run this command in the same directory.

```shell
terraform state list
```

Expect an empty list. Make sure that the two resources are gone in AWS. Close the operator terminal to discard its profile selection. Keep the evidence private.

</details>

<details>
<summary>Option C. Scan your own Terraform-managed AWS environment</summary>

Use the initialized Terraform directory that owns your recorded state. Choose one account, Region and workspace per scan. For a state that spans accounts or Regions, review the limits of [resource matching](ARCHITECTURE.md#provider-neutral-data-model) before interpreting a difference.

### Confirm Terraform can read the applied state

Use the scan terminal from section 5. Replace the path below with the root of your Terraform project. In PowerShell, run this command.

```powershell
Set-Location -LiteralPath "C:\work\platform-infra"
```

In Bash or Zsh, run this command instead.

```bash
cd "$HOME/work/platform-infra"
```

In that directory, run these commands one at a time.

```shell
terraform workspace show
terraform state list
```

Make sure that you recognize the workspace and the resources. If either command fails or the list is empty, stop. Review the directory, selected workspace and backend permissions.

Test the same state read that DriftCTL uses. The blocks discard JSON because it can contain secrets. In PowerShell, run this block.

```powershell
terraform show -json | Out-Null
$LASTEXITCODE
```

In Bash or Zsh, run this block instead.

```bash
terraform show -json > /dev/null
echo $?
```

Expect `0`. If you see another value, resolve the Terraform error before scanning. The comparison uses the last recorded state. Local edits to `.tf` files alone do not update it.

### Add the local scan configuration

If `driftctl.toml` already exists, review it and skip to [Run the scan](#run-the-scan). To use flags without a file, see the [full command](#full-command-alternative).

Otherwise, run this command in the project root.

```shell
driftctl init
```

Use this table to answer the prompts.

| Prompt | What to enter |
| --- | --- |
| `AWS CLI profile` | Your dedicated read-only profile. `driftctl-readonly` is an example name. |
| `AWS Region` | The Region containing the resources you intend to inspect, such as `eu-west-1`. |
| `Optional tag scope` | Enter a tag such as `Environment=dev`. Leave this blank to include all supported resources in scope, including global services. |

Look for `Created driftctl.toml`. Compare it with [the example configuration](../examples/driftctl.toml.example). The default project directory is `.`. DriftCTL stores the profile name without credentials.

Use a stable tag. For multiple tags, edit `tags` under `[scan]`, for example `tags = ["Project=Test", "Environment=dev"]`. The scan requires every tag on each side. If a tag matches only one side, a resource can appear missing or unmanaged.

Paths inside the file start at its directory. A command-line path starts at the terminal's current directory. Explicit flags override saved values. One or more `--tag` flags replace the saved tag list for that run.

<details>
<summary>Keep local scan evidence out of Git</summary>

If the project uses Git, add the paths below to its `.gitignore` before the first scan. Keep reports and audit logs private. Ignore rules do not remove files Git already tracks.

```gitignore
driftctl-output/
reports/*.md
audit/*.jsonl
```

</details>

### Run the scan

In the directory that contains `driftctl.toml`, run this command.

```shell
driftctl scan
```

Look for `Scan complete`. With the default paths, open `driftctl-output/live-report.md` and `driftctl-output/events.jsonl`. Follow [section 7](#7-read-the-results) before deciding whether anything needs to change.

### Full-command alternative

To scan without a configuration file, run one command below from a directory without `driftctl.toml`. Replace each path, profile, Region and tag with your own values. Omit `--tag Environment=dev` if you want all supported resources in scope.

Windows PowerShell

```powershell
driftctl scan --terraform-dir "C:\work\platform-infra" --profile driftctl-readonly --region eu-west-1 --tag Environment=dev --report "C:\work\platform-infra\driftctl-output\live-report.md" --audit "C:\work\platform-infra\driftctl-output\events.jsonl"
```

macOS or Linux

```bash
driftctl scan --terraform-dir "$HOME/work/platform-infra" --profile driftctl-readonly --region eu-west-1 --tag Environment=dev --report "$HOME/work/platform-infra/driftctl-output/live-report.md" --audit "$HOME/work/platform-infra/driftctl-output/events.jsonl"
```

Expect the same result as a configured scan with the same inputs. If a scan fails, follow [Troubleshooting](#9-troubleshooting).

</details>

## 7. Read the results

First, make sure that the scan finished. Run `$LASTEXITCODE` in PowerShell or `echo $?` in Bash or Zsh immediately after the scan. Another command can replace the exit code.

| Exit code | Meaning | What to do |
| --- | --- | --- |
| `0` | No findings, or no findings at or above an explicit `--fail-on` threshold. | Review the report and retain evidence according to your process. |
| `1` | The scan could not complete. Examples include unreadable state, unavailable AWS credentials and audit failures. | Fix the stated problem. Do not replace or edit an existing audit file to bypass an integrity failure. |
| `2` | A completed scan found drift at or above the selected `--fail-on` level. By default, any finding qualifies. Invalid arguments can also return `2` before a scan starts. | If the terminal shows a usage error, fix the command. Otherwise, review the new report and audit log. |

### Make sure that the scan covered the intended resources

1. Look for `Scan complete`. If the command failed, treat any files as unverified.
2. Open the Markdown report. Match its scan ID to the latest `scan` event in the audit log.
3. Compare `Expected`, `Live` and `Active tag scope` with the project and tags you selected.
4. Read `Collection Diagnostics` when present. Look for skipped types, missing parent resources or exclusions.
5. Review the individual findings. A new scan replaces the report and appends events to the log.

> [!WARNING]
> If both counts are zero, investigate before accepting `No drift detected.` A tag that matches nothing can return exit code `0`. A clean scan only covers supported attributes that DriftCTL compared.

Terraform can store a rule separately while DriftCTL compares it inside a security group. The scan totals count resource snapshots after filtering. They can differ from the number of entries in `terraform state list`.

| Drift type | Meaning |
| --- | --- |
| `missing` | Only the selected Terraform state contains the resource key. Review the account, Region and tags before assuming deletion. |
| `unmanaged` | Only the AWS inventory contains the key. Another workspace or project can manage the resource. |
| `modified` | Both inventories contain the same key, but one or more supported attributes differ. |

DriftCTL [matches VPCs and security groups by ID](ARCHITECTURE.md#provider-neutral-data-model) when both inventories provide IDs. Changing only the `Name` tag produces one modified resource if both sides stay in scope. A replacement with the same name and a new ID produces both `missing` and `unmanaged`.

### What a finding tells you

Use the finding ID to locate the change in the report. Review the values and impact before choosing a response.

| Finding field | What it means |
| --- | --- |
| **Severity** | The urgency level calculated from the changed resource and setting. |
| **Explanation** | Why DriftCTL identified a difference and why its rule selected that severity. |
| **Changed attributes** | The supported settings that differ. |
| **Expected values** | What Terraform's applied state records. |
| **Current/live values** | What DriftCTL read from AWS. |
| **Security, cost, and availability impact** | Each impact can read `NOT ASSESSED` when the available evidence is insufficient. |
| **Recommended next action** | The proposed response for human review. |
| **Remediation plan** | Suggested review steps and the approved-change path. |

For Lambda environment variables, ECS container settings and EventBridge targets, look for `added`, `removed` or `changed` beside each affected name. DriftCTL hides the values in all three outputs. Review the original configuration in a private session if you need the values. This protection applies to new scans. It does not change existing reports or logs.

### Severity levels

| Severity | Meaning | Typical examples |
| --- | --- | --- |
| `MINOR` | Lower urgency. | A tag-only change that triggers no higher-priority rule, or longer log retention. |
| `MODERATE` | A difference that needs review. | A DNS record value change or an ordinary extra resource. |
| `SEVERE` | A resource is missing or a protection weakened. | A missing resource, a public RDS instance or loss of expected deletion protection. |
| `CRITICAL` | A rule identified broad access. | Public IPv4 access to port 22, port 3389, all ports or all protocols, or an IAM role with administrator access. |

The [first matching rule](../src/driftctl/severity_rules.py) determines severity. The critical security group rule checks `0.0.0.0/0`. It does not cover `::/0`. DriftCTL evaluates differences only. A matching configuration can still contain unsafe settings.

> [!WARNING]
> Review findings with the resource owner. Obtain approval before making any change. DriftCTL never applies the recommendation.

## 8. Run future scans

Before another scan, renew expired sessions and make sure that the workspace and AWS identity still match your project. From the directory that contains `driftctl.toml`, run this command.

```shell
driftctl scan
```

From another directory, run `driftctl scan --config "path/to/driftctl.toml"` with the actual file path.

Use separate report and audit paths for each environment. Archive reports before the next run if you need their history. Keep an independent copy of the log to detect a missing file or missing final entries. See [audit evidence](ARCHITECTURE.md#reports-and-audit-evidence).

For a completed scan to return `2` only on severe or critical findings, run this command.

```shell
driftctl scan --fail-on severe
```

This option changes only the exit code. The report and audit log still include every finding.

The [standalone sample workflow](GITHUB_ACTIONS.md#1-run-a-dry-scan-with-github-actions) uses the default threshold. For manual clean confirmations, select both Slack options. [Scheduled sample messages](GITHUB_ACTIONS.md#optional-schedule-the-sample-scan-every-six-hours) require `DRIFTCTL_SAMPLE_SLACK=true`.

The [live AWS lab](GITHUB_ACTIONS.md#step-8-monitor-the-aws-lab-every-six-hours) has a separate schedule. When enabled, the current workflow reports clean results, drift and failures to Slack. Both schedules are off by default.

## 9. Troubleshooting

| Problem | Resolution |
| --- | --- |
| `driftctl` is not recognized | Run `pipx list`. If `drift-control` is installed, run `pipx ensurepath` and reopen the terminal. Otherwise, follow [section 4](#4-install-driftctl). |
| Windows blocks `driftctl.exe` | Ask the device administrator to review the restriction before reinstalling. |
| AWS credentials are missing or expired | Renew the selected profile's session and repeat [the identity test](#choose-an-aws-cli-credential-method). Compare the name with `aws_profile`. |
| Terraform cannot read state | Repeat the [state read test](#confirm-terraform-can-read-the-applied-state). Review backend credentials and installed providers separately from AWS inventory access. |
| `Saved plan is stale` | Generate a new plan. Review it again before applying it. A failed operation can still update state. |
| A tagged scan shows zero resources | Compare every tag on both sides. Review the account, Region and workspace. Check for a command-line tag overriding the saved list. |
| Counts differ but there are no findings | Review diagnostics and [matching keys](ARCHITECTURE.md#provider-neutral-data-model). AWS can supply records that DriftCTL excludes from unmanaged findings. |
| The scan reports an ambiguous resource | Find the conflicting entries in the named inventory. Make sure that each resource has its own ID. |
| The scan rejects the inventory | Export the applied state with `terraform show -json`. Check the AWS inventory keys against [the sample](../examples/live.json). Include the parent bucket for S3 settings. |
| The output paths overlap | Choose separate files for `--report` and `--audit`. Keep both paths separate from the scan inputs, configuration and Terraform files. |
| The audit log fails verification | Preserve the file. Stop automation and investigate with the owner. The previous report stays in place. |

For DriftCTL's own non-production test environments, deliberate drift scenarios, screenshots, and cleanup procedures, see [`docs/VALIDATION.md`](VALIDATION.md).
