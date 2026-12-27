# Run DriftCTL with GitHub Actions

Use [section 1](#1-run-a-dry-scan-with-github-actions) for a sample scan without AWS. Use [section 2](#2-scan-the-live-aws-lab) for the live AWS lab in Ireland. Both schedules are off by default.

| Goal | Where to start |
| --- | --- |
| Try a scan and see a Slack alert without AWS | [Run a dry scan with sample data](#1-run-a-dry-scan-with-github-actions) |
| Scan the live AWS lab in Ireland | [Set up the lab](#2-scan-the-live-aws-lab) or [run the scan again](#step-4-run-the-live-aws-lab-scan). |
| Send a live AWS result to Slack | [Connect the lab to Slack](#step-7-send-a-live-aws-result-to-slack) after the first successful scan. Then [test a drift alert](#test-a-live-drift-alert-optional). |
| Monitor the AWS lab every six hours | [Set up live monitoring](#step-8-monitor-the-aws-lab-every-six-hours). When enabled, the current workflow sends a Slack message for each scheduled result. |
| Find out why a run failed or a message did not arrive | [Troubleshooting](#3-troubleshooting) |

## 1. Run a dry scan with GitHub Actions

A dry scan compares sample files for Terraform and AWS. It never reads your infrastructure. Start a run in GitHub and download the report and audit log. Slack delivery is optional.

### What the scan compares

DriftCTL compares [expected.json](../tests/fixtures/monitor/expected.json), a sample of Terraform state, with a file that represents AWS. For example, [clean.json](../tests/fixtures/monitor/clean.json) matches the expected state. [critical.json](../tests/fixtures/monitor/critical.json) simulates public SSH access. [mixed.json](../tests/fixtures/monitor/mixed.json) contains three differences.

Choose one scenario. The six valid samples each use one expected resource. The [sample results](#step-5-compare-your-results-with-the-screenshots) show what to expect. The [local offline example](USAGE.md#6-choose-your-first-scan) uses a different pair of files and produces seven findings.

### What you need for a dry scan

| Item | When you need it |
| --- | --- |
| A GitHub repository with Actions enabled | Use an existing repository or [create one](https://github.com/new) with a README. |
| Permission to add workflows and run them | You need write access to start a manual run. Follow your team's review rules. |
| Your default branch name | Look under Code on GitHub. This guide uses `main` as an example. |
| A Slack workspace, private channel and app | Optional. Use these to receive test messages. |
| Permission to manage GitHub environments | Optional. Ask a repository administrator to store the Slack secret in step 3. |
| A GitHub account with read access | Sign in to download reports from GitHub or a Slack link. |

You can follow the browser steps without installing anything on your computer. You need no AWS credentials or Terraform files.

### Step 1. Add the sample workflow to your repository

<a name="what-goes-in-your-repository"></a>

Copy only the workflow file into your repository. When you start a run, GitHub creates a temporary computer called a runner. The `actions/checkout` step copies DriftCTL, its scripts, tests and sample files to the runner. The workflow installs DriftCTL, runs the tests and scans your chosen sample.

1. Open the [standalone workflow file](../examples/drift-monitor.yml) in the DriftCTL repository.
2. Review the file and select the copy icon beside **Raw**.
3. In your own GitHub repository, select **Code** → **Add file** → **Create new file**.
4. In **Name your file**, enter `.github/workflows/drift-monitor.yml`. If that file exists, use `.github/workflows/driftctl-sample.yml` instead.
5. Paste the entire file into the editor. Use the two examples below to review the schedule and source settings before you save.

   <details>
   <summary>Keep the schedule off for the first scan</summary>

   Find the two lines above `permissions:` in the workflow. Leave both `#` symbols in place, as shown below.

   ```yaml
     # schedule:
     #   - cron: '17 */6 * * *'
   ```

   A `#` marks a comment, so GitHub ignores the rest of that line. If the symbols are missing, replace those two lines with the block above. Keep the spaces as shown. You can still start a scan manually. You can [schedule the sample](#optional-schedule-the-sample-scan-every-six-hours) later.

   </details>

   <details>
   <summary>Keep both copies of the DriftCTL source settings</summary>

   Find both `actions/checkout@v7` steps. In each step, compare the lines under `with:` with the example below.

   ```yaml
             repository: heyohjayy/DriftCTL
             ref: 1b9fad7f22230c56d13d807beb72e3e319dbf977
   ```

   Keep both copies exactly as shown. The `repository` value tells GitHub where to fetch DriftCTL. Your own repository holds the workflow file.

   The `ref` value is a commit ID, a unique identifier for a saved version of the code. It keeps the scan and Slack notification code on the same version, even when DriftCTL changes. You do not need to open the commit or copy its files.

   </details>

6. Select **Commit changes**. If your team uses pull requests, merge the change into your default branch.
7. Open **Actions** in your repository. Look for **DriftCTL sample scan** in the sidebar.

### Step 2. Run your first scan

1. In your repository, open **Actions** → **DriftCTL sample scan**.
2. Select **Run workflow** and choose your default branch.
3. Choose `clean`. Leave both Slack boxes clear.
4. Select **Run workflow** again to start the scan.
5. Open the new run and select **Summary**.

Look for `Clean (exit 0)` and `No alert.` The `monitor` job passes. GitHub skips `notify` because you left Slack delivery off.

Select **Download verified reports and audit logs** in the summary. Extract the ZIP and compare the two files.

| File | What to look for |
| --- | --- |
| `clean/report.md` | Find `No drift detected.` and the scan ID. |
| `clean/events.jsonl` | Find the `scan` event. Match its `scan_id` to the ID in the report. Each line records one event. |

To preview drift without Slack, repeat the run with `mixed`. Look for three findings in the GitHub summary.

<details>
<summary>Run the mixed sample from a terminal with GitHub CLI</summary>

If you use the browser steps above, skip this section. To use the terminal, install GitHub CLI if needed. Open a terminal in your local copy of the repository where you added the workflow.

If you need to sign in, run the command below and follow the prompts.

```shell
gh auth login
```

Wait for GitHub CLI to confirm your account. If you chose `driftctl-sample.yml` in step 1, replace `drift-monitor.yml` with that filename. Run the command below to start the mixed sample.

```shell
gh workflow run drift-monitor.yml -f scenario=mixed -f send_slack=false -f notify_clean=false
```

Open **Actions** → **DriftCTL sample scan** and select the latest run on your default branch. Look for a critical alert preview in **Summary**. GitHub skips the Slack job.

</details>

### Step 3. Connect Slack (optional)

If you want Slack alerts, complete these three steps once. Otherwise, skip to [the sample results](#step-5-compare-your-results-with-the-screenshots) or [the optional schedule](#optional-schedule-the-sample-scan-every-six-hours).

<details>
<summary>3a. Create a private Slack channel</summary>

If you already use a private channel, join it and continue to step 3b.

1. In Slack, select **+** in the sidebar, then **Channel**.
2. If Slack offers templates, select **Blank channel**.
3. Enter a name such as `drift-alerts`.
4. Choose **Private** and select **Create**.
5. Invite the people who need the alerts.

Make sure that the channel appears under **Channels** with a lock icon.

If you cannot create a channel, ask your workspace owner for help. See [Slack's channel instructions](https://slack.com/help/articles/201402297-Create-a-channel).

</details>

<details>
<summary>3b. Create a Slack app and connect it to the channel</summary>

A webhook is a secret URL that lets the app post to one channel. Keep it out of code, screenshots and logs.

If you already have an app, open it and start at item 4.

1. Open [Your Apps](https://api.slack.com/apps) and sign in to your workspace.
2. Select **Create New App** → **Pick features** → **Continue**. If Slack shows **From scratch**, select that option.
3. Name the app `DriftCTL`. Choose the workspace that contains your channel and select **Create App**.
4. Open **Incoming Webhooks** in the app settings.
5. Turn on **Activate Incoming Webhooks**.
6. Select **Add New Webhook to Workspace**.
7. Choose your private channel and authorize the app.
8. Under **Webhook URLs for Your Workspace**, find your channel and copy its URL.

Paste the URL only into the GitHub secret in step 3c.

To use the [DriftCTL icon](../assets/driftctl-slack.png), download the PNG. In the [app settings](https://api.slack.com/apps), open **Basic Information** → **Display Information**. Upload the PNG as the app icon and save the change. The icon appears beside the app name in Slack.

If Slack requires approval, ask your workspace administrator to approve the app. See [Slack's webhook guide](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/).

</details>

<details>
<summary>3c. Store the webhook in your GitHub repository</summary>

1. In your repository, open **Settings** → **Environments**.
2. Open `slack-notifications`. If it is missing, select **New environment**, enter that name and select **Configure environment**.
3. Under **Deployment branches and tags**, choose **Selected branches and tags**.
4. Select **Add deployment branch or tag rule**.
5. Choose **Branch** and enter your exact default branch name, for example `main`.
6. Save the rule. Keep access limited to that branch.
7. Under **Environment secrets**, select **Add environment secret**.
8. Enter `SLACK_WEBHOOK_URL` as the name.
9. Paste the webhook URL from step 3b into the value field and select **Add secret**.

Make sure that GitHub lists `SLACK_WEBHOOK_URL` under **Environment secrets** for `slack-notifications`.

Only the delivery job uses this secret. If **Environments** is missing, ask an administrator to check your [GitHub plan and permissions](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments). You can still use the GitHub preview without Slack.

</details>

### Step 4. Send test notifications

1. Open **Actions** → **DriftCTL sample scan** → **Run workflow**.
2. Choose your default branch and the `mixed` scenario.
3. Select **Send this test notification to Slack**.
4. Leave **Include a confirmation when the scan is clean** clear.
5. Select **Run workflow** to start the test.
6. Open the run summary. Make sure that `monitor` and `notify` both pass.
7. Open the private Slack channel you chose in step 3b.

Look for one message with `Test` and `CRITICAL DRIFT DETECTED` in the heading. DriftCTL lists all three findings in order of severity.

![One Slack message lists critical, moderate and minor drift in order of severity.](screenshots/35-slack-mixed-severity-drift.png)

Select **Download report and audit log** in Slack. Extract the ZIP and match these IDs to `mixed/report.md`.

| Finding | Severity | Resource |
| --- | --- | --- |
| `DRIFT-0002` | Critical | `public-ssh` |
| `DRIFT-0001` | Moderate | `extra-group` |
| `DRIFT-0003` | Minor | `monitor` |

<a name="6-compare-your-results-with-the-screenshots"></a>

### Step 5. Compare your results with the screenshots

Choose any scenario below. To send another notification, repeat [step 4](#step-4-send-test-notifications) with that scenario. For `clean`, select both Slack boxes. If you only want the GitHub summary, leave both boxes clear.

| Scenario | What changed | Result |
| --- | --- | --- |
| `clean` | Nothing changed | No alert by default |
| `minor` (folder `ordinary`) | The Owner tag changed from platform to operations | Minor, informational |
| `moderate` | A new rule allows TCP port 443 from `10.0.0.0/8` | Moderate, review required |
| `severe` | The expected security group is missing | Severe, urgent review |
| `critical` | A new rule allows SSH on port 22 from any IPv4 address | Critical, immediate attention required |
| `mixed` | Public SSH, an extra group, and a changed tag | One critical alert with all three findings |
| `failure` (manual only) | Invalid inventory file | Scan failed, investigation required |

Each sample drift alert shows the resource, change, expected and current values, and recommended action. [Live AWS alerts](#7c-confirm-delivery) show counts and a run link. They omit resource details.
The engineer decides what to change. DriftCTL never applies the recommendation.

<details>
<summary>Send a clean scan confirmation</summary>

Choose `clean`, select both Slack boxes and start the run. Open your channel and look for one expected resource, one live resource and zero findings.

![Slack confirms one expected resource, one live resource and zero findings.](screenshots/31-slack-clean-confirmation.png)

</details>

<details>
<summary>Compare minor and moderate alerts</summary>

Run `minor` with Slack delivery on. Look for the change to the Owner tag from `platform` to `operations`.
Run `moderate` next. Look for the rule that allows TCP port 443 from `10.0.0.0/8`.

![Slack shows a minor ownership change and a moderate inbound rule change.](screenshots/32-slack-minor-moderate-drift.png)

</details>

<details>
<summary>Compare severe and critical alerts</summary>

Run `severe` with Slack delivery on. Look for the missing security group.
Run `critical` next. Look for SSH access from any IPv4 address on port 22.

![Slack shows a missing security group and public SSH access in two separate scans.](screenshots/33-slack-severe-critical-drift.png)

</details>

#### Read the report and audit log

1. Open your `critical` run. If you skipped it, start one from [step 2](#step-2-run-your-first-scan) with `critical` selected.
2. Download the ZIP from the summary or the Slack alert.
3. Extract the ZIP and open `critical/report.md`.
4. Find `DRIFT-0001`. Compare the expected and current rules for port 22.
5. Read the recommended action and the approval requirement.

Look for one critical finding under **Networking** and a **Remediation Plan** below it.

![The critical report shows port 22 open to any IPv4 address and lists the steps for review.](screenshots/34-critical-drift-report.png)

Open `critical/events.jsonl`. Match `scan_id` in the `scan` event to the scan ID at the top of the report.

GitHub stores the ZIP as a downloadable file called an artifact. The workflow requests seven days of storage. It compares the downloaded files with the originals before it adds the link to the summary.

#### Recognize an intentional failure

Choose `failure` in [step 4](#step-4-send-test-notifications) and run the test with Slack delivery on. This scenario uses invalid data on purpose.

Look for a red `monitor` job and a green `notify` job. In Slack, look for `SCAN FAILED` and a link to the run.

![Slack reports the intentional scan failure and links to the workflow run.](screenshots/36-slack-scan-failure.png)

Select **View workflow run** in Slack to inspect the error. This test produces no report or audit log.

<a name="5-run-the-sample-every-six-hours-optional"></a>

### Optional. Schedule the sample scan every six hours

> [!NOTE]
> The sample schedule is off by default. When enabled, it requests the same clean sample four times a day and uses GitHub Actions minutes.
> It cannot tell you whether your AWS environment changed.

1. Open the workflow file you added in step 1. Select the pencil icon to edit it.
2. Find the commented lines for `schedule` and `cron` just above `permissions:`.
3. Replace both lines with the YAML below. Align `schedule` with `workflow_dispatch` under the existing `on:` key.

```yaml
  schedule:
    - cron: '17 */6 * * *'
```

4. Save the change to the default branch through your normal review process.
5. After the next scheduled time, open **Actions** → **DriftCTL sample scan**.
6. Find a run with the event **Schedule**.
7. Open **Summary** and look for `Clean (exit 0)`. Download the ZIP as in [step 2](#step-2-run-your-first-scan).

GitHub requests runs at 00:17, 06:17, 12:17 and 18:17 UTC. [Scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) use the default branch and can start late.

<details>
<summary>Send scheduled sample results to Slack or turn them off</summary>

Manual checkboxes apply to one run. Scheduled runs save reports in GitHub and skip Slack by default.

1. Complete [step 3](#step-3-connect-slack-optional) and test delivery in [step 4](#step-4-send-test-notifications).
2. In your repository, open **Settings** → **Secrets and variables** → **Actions** → **Variables**.
3. Select **New repository variable**.
4. Enter `DRIFTCTL_SAMPLE_SLACK` as the name and `true` as the value.
5. Select **Add variable**.

After the next scheduled run, look for a [clean test confirmation](#step-5-compare-your-results-with-the-screenshots) or a failure alert in Slack.

Store only `true` or `false` in this variable. Keep the secret URL in the environment from step 3c.

To silence scheduled messages, set the variable to `false`. To stop scheduled runs, comment out both schedule lines again. Manual runs remain available.

</details>

<details>
<summary>For DriftCTL contributors only</summary>

In the DriftCTL repository, use [Drift monitor (offline)](../.github/workflows/drift-monitor.yml). It reads the files from this repository. On a pull request that changes monitor files, open **Checks** and select **monitor**. The summary shows six sample scans. Pull requests never send Slack messages. The optional schedule applies only to the [standalone sample workflow](../examples/drift-monitor.yml).

</details>

<a name="2-monitor-live-aws-infrastructure-every-six-hours"></a>

## 2. Scan the live AWS lab

> [!IMPORTANT]
> The live workflow compares one Terraform-managed VPC and one security group in Ireland (`eu-west-1`). It cannot scan an arbitrary state file or find extra AWS resources. To scan your own project, use [option C in the usage guide](USAGE.md#6-choose-your-first-scan).
> Start the lab manually. The [six-hour schedule](#step-8-monitor-the-aws-lab-every-six-hours) is off by default. Leave both Slack boxes clear for the first scan.
> The sample schedule in section 1 only repeats the clean sample. It cannot start a live AWS scan.

### How live monitoring works

GitHub reads the lab state from S3. It asks AWS for the current settings of both resources. DriftCTL compares the results and writes a report and an audit log. The lab workflow can run while your computer is off.

The [Linux walkthrough](LINUX_USAGE.md) uses the same network example with local state. This workflow reads a dedicated S3 state file. Keep the two labs in separate directories and use separate state files.

If you already tested the GitHub Actions lab on a feature branch, [move access to the default branch](#move-an-existing-lab-to-the-default-branch). Reuse your bucket, role and Slack webhook.

You can skip the dry scan. Use a separate test account and keep the state file private. Budget for [S3 storage and requests](https://aws.amazon.com/s3/pricing/) and your GitHub Actions usage.

### Why live scans need access to Terraform state

Terraform state records the resources that Terraform manages and their last recorded values. A live scan compares that record with what AWS reports now. The `.tf` files describe what you want, which can include changes that you have not applied.

A GitHub-hosted runner is a temporary computer that runs your workflow. It cannot read a state file stored only on your laptop. With remote state, the workflow can read the same record as your team, even when your laptop is off.

### Why we use a private S3 bucket

A backend is where Terraform stores state. We chose S3 for this lab because it supports version history and Terraform file locks. Version history lets an administrator recover an earlier state. A lock prevents two Terraform runs from writing at the same time.

Keep the bucket private. [State can contain passwords and other sensitive values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data). Keep raw state out of Git, workflow logs, artifacts, and Slack. See [how the live scan works](ARCHITECTURE.md#remote-state-and-live-monitoring).

### How to reuse an existing remote backend

| Where is your state? | What to do |
| --- | --- |
| On your computer | You can [scan locally](USAGE.md#6-choose-your-first-scan). For automation, plan a separate migration with your team. |
| In an existing remote backend | Keep your backend. The included lab workflow requires the S3 layout below. For a different project, use [local scanning](USAGE.md#6-choose-your-first-scan). |
| No state yet | [Set up a private S3 bucket](#set-up-private-s3-state-for-a-new-lab) before you create resources. |

### What you need for live monitoring

| Item | When you need it |
| --- | --- |
| Terraform directory and workspace | Use a dedicated directory for the lab. Keep Terraform in its default workspace. |
| Remote state | Use the lab S3 bucket from step 1. Keep the state file private. |
| [Terraform 1.10 or later](https://github.com/hashicorp/terraform/releases/tag/v1.10.0), [AWS CLI 2.32.0 or later](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html) and PowerShell | Terraform uses S3 lock files. The IAM user instructions use `aws login`. The GitHub runner uses Terraform `1.14.8` and AWS provider `5.100.0`. |
| AWS administrator and lab operator | The administrator prepares the operator identity, bucket and permissions. The operator runs Terraform in the same account. |
| Your own reviewed copy of DriftCTL | Enable Actions. Make sure that your [GitHub plan supports environments and branch restrictions](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments). The live workflow needs the [project files](#3g-prepare-the-workflow-files). |
| [GitHub CLI](https://cli.github.com/) and repository access | A repository administrator sets up the environments and reads the repository identity. You need write access to start manual runs. |
| Separate read-only AWS role | The live scan uses the [lab role](#3c-create-the-read-only-policy) to read state and AWS resources. The local [inventory policy](../infra/iam/driftctl-read-only-policy.json) cannot read the S3 state object. |
| Trusted default branch | This guide uses `main`. Use the same branch in the workflow, GitHub environments and AWS trust policy. |
| Slack channel and webhook | Optional for manual scans. [Test Slack](#step-7-send-a-live-aws-result-to-slack) before you turn on scheduled alerts. |
| Lab state | Use the default workspace, the key `development/terraform.tfstate` and the two resources from step 2. |

### Prepare the lab operator

Keep three identities separate. An administrator grants access. The operator creates and removes the lab. The GitHub role in step 3 only reads the lab.

Run these commands in PowerShell to see the installed versions.

```powershell
aws --version
terraform version
gh --version
```

Compare the versions with the table above. If you need a tool, follow the [installation guide](USAGE.md#3-install-required-tools) or the GitHub CLI link above.

If you already have an approved operator profile, keep it. For [IAM Identity Center](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html), use the assigned permission set. Follow the profile instructions in step 2 for your sign-in method.

<details>
<summary>Set up the IAM user shown in the screenshots</summary>

Use this path only if your account supports [IAM user console access](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_users_create.html) and your administrator approves it.

1. As the administrator, open **IAM** → **IAM users**. If `driftctl-lab-admin` already exists, review its access and skip to item 4.
2. Select **Create user**. Enter `driftctl-lab-admin` and enable **AWS Management Console access**. If prompted, choose the IAM user option.
3. Set up the console password through your approved process. Select **Next**.
4. For an existing user, open **Permissions** → **Add permissions**.
5. Choose **Attach policies directly**. Select `SignInLocalDevelopmentAccess`. Select **Next** and finish with **Create user** or **Add permissions**.
6. Give the operator the account sign-in URL through an approved channel. Ask them to sign in and set up [multi-factor authentication](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).

[SignInLocalDevelopmentAccess](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html) lets the CLI request temporary credentials. The operator still needs both policies in step 2. Do not create access keys or select the root session.

</details>

### Step 1. Configure remote Terraform state

If you already created this lab and saved its state in S3, skip to [GitHub access to AWS](#step-3-configure-github-authentication-with-aws). Keep this lab separate from existing infrastructure.

#### Set up private S3 state for a new lab

Use this example only for a new project with no existing state. The example uses Ireland (`eu-west-1`). Keep the bucket, operator and GitHub role in the same AWS account.

1. As the AWS administrator, open [Amazon S3 in Ireland](https://eu-west-1.console.aws.amazon.com/s3/home?region=eu-west-1).
2. Select **General purpose buckets** → **Create bucket**.
3. Use the [bucket settings](https://docs.aws.amazon.com/AmazonS3/latest/userguide/create-bucket-overview.html) below.

| Field | Value |
| --- | --- |
| Region | Europe (Ireland), `eu-west-1` |
| Bucket type and namespace | General purpose, shared global namespace |
| Bucket name | Use a unique name such as `driftctl-lab-state-euw1-<random-suffix>`. Replace the entire suffix, including the brackets. |
| Object Ownership | ACLs disabled (Bucket owner enforced) |
| Block Public Access | Keep all four boxes selected. |
| Bucket Versioning | Enable |
| Default encryption | Server-side encryption with Amazon S3 managed keys (SSE-S3) |
| Object Lock | Disable. Terraform uses its own temporary lock file. |

4. Select **Create bucket**.
5. Copy the exact bucket name for the policy and Terraform.
6. Open **Properties** and review versioning and encryption.
7. Open **Permissions** and make sure that **Block all public access** is on.

Leave the bucket empty. Terraform creates the state file when it needs to save state. [AWS recommends a 15-minute wait after you first enable versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/manage-versioning-examples.html) before you write objects. Use that time to grant access and connect PowerShell in step 2.

### Step 2. Configure AWS permissions

> [!NOTE]
> We created this AWS account for testing and plan to close it after the lab.
> The screenshots show the lab account ID, IAM user ID, bucket name, resource IDs and local Windows paths.
> Use your own values when you follow the steps.

#### Give the lab operator access

The operator needs permission to manage the lab network and use the S3 backend. For the GitHub Actions lab, complete both parts below. For the local example in the [usage guide](USAGE.md#prepare-the-example), use only the network policy.

If your administrator manages permissions centrally, ask them to grant equivalent permissions to the operator role. Skip the IAM user attachment steps in that case.

##### 1. Grant the operator access to create and remove the lab network

<details>
<summary>Show the network policy and attachment steps</summary>

This example grants network reads across Ireland. It allows changes to VPCs and security groups with both lab tags. Other resources with the same two tags can also match. Use a dedicated account and reserve these tags for the lab.

1. As the administrator, open **IAM** → **Policies** → **Create policy** → **JSON**.
2. Replace the editor contents with the policy below.
3. Replace every `YOUR_ACCOUNT_ID` with the 12-digit lab account ID.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadNetworkDetailsInIreland",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeVpcs",
        "ec2:DescribeVpcAttribute",
        "ec2:DescribeSecurityGroups",
        "ec2:DescribeSecurityGroupRules",
        "ec2:DescribeNetworkAcls",
        "ec2:DescribeRouteTables",
        "ec2:DescribeNetworkInterfaces"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "eu-west-1"
        }
      }
    },
    {
      "Sid": "CreateTaggedLabVpc",
      "Effect": "Allow",
      "Action": [
        "ec2:CreateVpc"
      ],
      "Resource": "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:vpc/*",
      "Condition": {
        "StringEquals": {
          "aws:RequestTag/Project": "DriftCTLExample",
          "aws:RequestTag/Purpose": "read-only-drift-scan-demo"
        }
      }
    },
    {
      "Sid": "CreateTaggedLabSecurityGroup",
      "Effect": "Allow",
      "Action": [
        "ec2:CreateSecurityGroup"
      ],
      "Resource": "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:security-group/*",
      "Condition": {
        "StringEquals": {
          "aws:RequestTag/Project": "DriftCTLExample",
          "aws:RequestTag/Purpose": "read-only-drift-scan-demo"
        }
      }
    },
    {
      "Sid": "UseOnlyLabVpcsForSecurityGroups",
      "Effect": "Allow",
      "Action": [
        "ec2:CreateSecurityGroup"
      ],
      "Resource": "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:vpc/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Project": "DriftCTLExample",
          "aws:ResourceTag/Purpose": "read-only-drift-scan-demo"
        }
      }
    },
    {
      "Sid": "TagOnlyDuringCreation",
      "Effect": "Allow",
      "Action": [
        "ec2:CreateTags"
      ],
      "Resource": [
        "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:vpc/*",
        "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:security-group/*"
      ],
      "Condition": {
        "StringEquals": {
          "ec2:CreateAction": [
            "CreateVpc",
            "CreateSecurityGroup"
          ]
        }
      }
    },
    {
      "Sid": "ManageTaggedLabVpc",
      "Effect": "Allow",
      "Action": [
        "ec2:ModifyVpcAttribute",
        "ec2:DeleteVpc"
      ],
      "Resource": "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:vpc/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Project": "DriftCTLExample",
          "aws:ResourceTag/Purpose": "read-only-drift-scan-demo"
        }
      }
    },
    {
      "Sid": "CloseAndDeleteTaggedLabSecurityGroups",
      "Effect": "Allow",
      "Action": [
        "ec2:RevokeSecurityGroupEgress",
        "ec2:RevokeSecurityGroupIngress",
        "ec2:DeleteSecurityGroup"
      ],
      "Resource": "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:security-group/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Project": "DriftCTLExample",
          "aws:ResourceTag/Purpose": "read-only-drift-scan-demo"
        }
      }
    }
  ]
}
```

4. Select **Next**. Name the policy `DriftCTL-Lab-Terraform-Network`.
5. Review the permissions and select **Create policy**.
6. Open **IAM users** → **driftctl-lab-admin** → **Permissions** → **Add permissions** → **Add permissions**.
7. Choose **Attach policies directly** and select `DriftCTL-Lab-Terraform-Network`.
8. Select **Next** → **Add permissions**. Look for the policy in the user's permissions list.

The [tagging condition](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/supported-iam-actions-tagging.html) allows Terraform to set tags during creation. The optional tag test in step 6 needs separate, temporary access.

</details>

##### 2. Grant the operator access to the state and lock files

This policy allows Terraform to list names in one dedicated bucket and read or write one state file. It allows deletion only for the temporary lock file. Use this policy for the operator only. The GitHub lab scan uses a separate read-only role. See [Terraform S3 permissions](https://developer.hashicorp.com/terraform/language/backend/s3#permissions-required).

1. In [IAM](https://console.aws.amazon.com/iam/), select **Policies** → **Create policy** → **JSON** as the administrator.
2. Replace the editor contents with the policy below.
3. Replace all three occurrences of `YOUR_BUCKET_NAME` with the name from step 1.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListDedicatedStateBucket",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME"
    },
    {
      "Sid": "ReadAndWriteDevelopmentState",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/development/terraform.tfstate"
    },
    {
      "Sid": "ManageDevelopmentLock",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/development/terraform.tfstate.tflock"
    }
  ]
}
```

4. Select **Next**.
5. Name the policy `DriftCTL-Lab-Terraform-State`.
6. Select **Create policy**.
7. Open **IAM users** → **driftctl-lab-admin** → **Permissions**.
8. Select **Add permissions** → **Add permissions** → **Attach policies directly**.
9. Select `DriftCTL-Lab-Terraform-State`.
10. Select **Next** → **Add permissions**.

Look for `1 policy added`. Make sure that `DriftCTL-Lab-Terraform-State` appears under **Permissions policies**. The screenshot shows three policies because the lab user already had two. Your count can differ.

![IAM reports one policy added and shows three policies attached directly to the lab user.](screenshots/37-iam-policy-attached.png)

#### Connect PowerShell to the lab account

Open a fresh PowerShell window without access keys set in the environment. Replace the example profile names if your organization uses different names.

If you already have an approved operator role, skip to [existing operator profiles](#existing-operator-profiles). For the IAM user path, follow the next two commands first.

For the IAM user, run this command. In your browser, select the card labeled `driftctl-lab-admin`. If you only see `root`, select **New sign-in** and sign in as the IAM user.

```powershell
aws login --profile driftctl-lab --region eu-west-1
```

Look for a message that identifies `driftctl-lab-admin`. If the message identifies `root`, stop and [sign in with the lab user](#aws-authentication-errors).

For this IAM user, [let Terraform request temporary credentials from the AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html). The `driftctl-lab-tf` profile uses the `driftctl-lab` session. Keep the output of `export-credentials` private.

If you already use `driftctl-lab-tf` for another project, choose a different name throughout this guide. Run this command once to create the Terraform profile.

```powershell
aws configure set credential_process 'aws configure export-credentials --profile driftctl-lab --format process' --profile driftctl-lab-tf
```

##### Existing operator profiles

If you just configured `driftctl-lab-tf`, skip to [Select the operator profile](#select-the-operator-profile).

For an existing IAM Identity Center profile, run `aws sso login --profile YOUR_OPERATOR_PROFILE` with your assigned profile name. For other profiles, use your approved sign-in method.

##### Select the operator profile

For an existing operator profile, replace `driftctl-lab-tf` with its name. Run the block below in the same PowerShell window.

```powershell
$env:AWS_PROFILE = 'driftctl-lab-tf'
$env:AWS_REGION = 'eu-west-1'
$env:AWS_DEFAULT_REGION = 'eu-west-1'
aws sts get-caller-identity --query Arn --output text
```

Make sure that the AWS identifier (ARN) contains your account ID and names the approved operator. For the example user, expect `:user/driftctl-lab-admin`. If the account or identity differs, stop. Keep this PowerShell window open for the remaining commands.

#### Configure Terraform in a new directory

Run this block in PowerShell to create the development directory and open it. If the directory already exists, stop and inspect it before you proceed.

```powershell
$lab = Join-Path $HOME 'Documents\DevOps\driftctl-aws-lab\environments\development'
if (Test-Path -LiteralPath $lab) { throw 'Choose a new, empty directory.' }
New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null
Set-Location -LiteralPath $lab
```

Make sure that the prompt ends in `driftctl-aws-lab\environments\development>`.

1. In your editor, create `backend.tf` in the development directory.
2. Paste the configuration below into the file.
3. Replace `YOUR_BUCKET_NAME` with the bucket name from step 1.
4. Replace `YOUR_ACCOUNT_ID` with the 12-digit account ID from the identity command.
5. Keep the quotes and save the file.

```hcl
terraform {
  backend "s3" {
    bucket              = "YOUR_BUCKET_NAME"
    key                 = "development/terraform.tfstate"
    region              = "eu-west-1"
    encrypt             = true
    use_lockfile        = true
    allowed_account_ids = ["YOUR_ACCOUNT_ID"]
  }
}
```

The key is the path to the state file in S3. The policy covers only the `default` workspace. Keep credentials out of `backend.tf`. Exclude `.terraform/`, `*.tfstate*` and saved plans from Git.

Run this command in PowerShell to display the file you saved.

```powershell
Get-Content -LiteralPath .\backend.tf
```

Compare the bucket name, account ID and region with your lab. Look for `development/terraform.tfstate` and make sure that `encrypt` and `use_lockfile` both show `true`.

The screenshot shows how we copied a prepared file. If you created `backend.tf` above, skip the `Copy-Item` command in the screenshot.

![PowerShell displays the development state key, Ireland Region, encryption and lock settings in backend.tf.](screenshots/38-terraform-s3-backend.png)

#### Test the connection

Wait 15 minutes from the time you enabled bucket versioning in step 1. Stop if any command fails.

Replace `YOUR_BUCKET_NAME` with your bucket name. Run this command to count the objects in the new bucket.

```powershell
aws s3api list-objects-v2 --bucket YOUR_BUCKET_NAME --no-paginate --query KeyCount --output text
```

Look for `0` below `list-objects-v2`. If the bucket contains objects, stop and make sure that you selected the correct bucket.

![PowerShell shows the lab user and a count of zero objects in the new S3 bucket.](screenshots/39-s3-bucket-access.png)

The screenshot also shows the full identity response for both profiles. The earlier command displays only the ARN.

##### Connect Terraform to S3

In the development directory, run this command to initialize the S3 backend.

```powershell
terraform init -input=false
```

Look for `Successfully configured the backend "s3"!` and `Terraform has been successfully initialized!`. If Terraform asks to migrate state, stop. These steps assume a new lab.

Run this command to display the active workspace.

```powershell
terraform workspace show
```

Make sure that Terraform prints `default` before you continue.

Run this command to validate `backend.tf`.

```powershell
terraform validate
```

Look for `Success! The configuration is valid.`

Run this command to test state locking before you add any resource definitions.

```powershell
terraform plan -input=false -lock-timeout=30s
```

Expect `No changes.` The directory contains only `backend.tf`, so Terraform has no resources to create. The state file can still be absent. Do not upload a blank file.

![Terraform connects to S3, shows the default workspace, validates the configuration and reports no changes.](screenshots/40-terraform-s3-initialization.png)

#### Lab example: a VPC and a security group

If both lab resources already exist in the state file, skip this example. Continue to [GitHub authentication with AWS](#step-3-configure-github-authentication-with-aws).

Use a test account for this example. Terraform will create a virtual private cloud (VPC) and a closed security group with no attached instances. The operator needs separate permission to create, tag, read and remove those resources. The S3 policy above only grants access to state and its lock.

##### Prepare the network configuration

1. Open the [Terraform network example](../examples/live-usage/driftctl-example-security-group.tf) and review its two resource definitions.
2. In the development directory, create `main.tf` beside `backend.tf`.
3. Copy the entire example into `main.tf`.
4. Set the default for `aws_region` to `"eu-west-1"`. In `required_providers`, replace `">= 5.0"` with `"= 5.100.0"` to match the lab runner. Keep the example names, addresses and tags.
5. Save `main.tf`. Keep `backend.tf` unchanged.

In the same PowerShell window, run this command to install the AWS provider that `main.tf` requires.

```powershell
terraform init -input=false
```

Look for `Terraform has been successfully initialized!`. Run the following command to validate both files.

```powershell
terraform validate
```

Continue only if Terraform reports `Success! The configuration is valid.`

##### Save and review the network plan

Run this command to preview the changes and save the plan in the development directory.

```powershell
terraform plan -input=false -lock-timeout=30s -out="driftctl-lab.tfplan"
```

Look for `aws_vpc.driftctl_example` and `aws_security_group.driftctl_example`. The summary must say `Plan: 2 to add, 0 to change, 0 to destroy.` If the plan includes anything else, stop.

![Terraform plans two additions, no changes and no deletions, then saves the plan.](screenshots/41-terraform-network-plan.png)

##### Apply the plan and verify the saved state

> [!WARNING]
> Review the two additions before you continue. [Terraform applies a saved plan without asking for confirmation](https://developer.hashicorp.com/terraform/cli/commands/apply#saved-plan-mode). This creates real AWS resources.

If you approve both additions, run this command to create the lab network.

```powershell
terraform apply -input=false "driftctl-lab.tfplan"
```

Look for `Apply complete! Resources: 2 added, 0 changed, 0 destroyed.`

Run these commands to list the resources in Terraform state and display their AWS IDs.

```powershell
terraform state list
terraform output
```

Look for the two resource names from the plan. The VPC ID starts with `vpc-` and the security group ID starts with `sg-`.

Replace `YOUR_BUCKET_NAME` with your bucket name. Run this command to list the saved state file without displaying its contents.

```powershell
aws s3api list-objects-v2 --bucket YOUR_BUCKET_NAME --prefix development/terraform.tfstate --query "Contents[].{Key:Key,Size:Size,LastModified:LastModified}" --output table
```

Find `development/terraform.tfstate` in the table. Make sure that its size is greater than zero.

Run this command again to compare the new AWS resources with the Terraform configuration.

```powershell
terraform plan -input=false -lock-timeout=30s
```

Look for `Refreshing state` beside both resource names. The final message must say `No changes. Your infrastructure matches the configuration.`

![Terraform creates the VPC and security group. S3 lists development/terraform.tfstate and the next plan reports no changes.](screenshots/42-terraform-s3-state-baseline.png)

This confirms that Terraform can read the lab resources and their saved state. GitHub Actions still needs its own access test.

### Step 3. Configure GitHub authentication with AWS

[OpenID Connect (OIDC)](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) lets a GitHub Actions job request temporary AWS credentials. You can keep AWS access keys out of GitHub.

These steps cover the S3 lab in Ireland. The screenshots show our test account. Use your own account, bucket, repository and branch. The workflow cannot read another backend without changes to the code and permissions.

#### 3a. Limit the GitHub environment to one branch

Use the repository's default branch. Limit changes to trusted contributors because workflows on this branch can request access to the lab state.

1. In the repository that will run the job, open **Settings** → **Environments** → **New environment**.
2. Enter `aws-drift-lab` and select **Configure environment**.
3. Under **Deployment branches and tags**, choose **Selected branches and tags**.
4. Select **Add deployment branch or tag rule** and choose **Branch**.
5. Enter the default branch name, such as `main`. Omit `refs/heads/`.
6. Select **Add rule**.

Make sure that GitHub shows one branch and zero tags. Save the branch name for step 3e. The screenshots in this section show our earlier test branch. Use your default branch instead.

![GitHub limits aws-drift-lab to one branch and allows no tags.](screenshots/43-github-environment-branch.png)

#### 3b. Add GitHub as an identity provider in AWS

1. As an AWS administrator, open **IAM** → **Identity providers**.
2. If `token.actions.githubusercontent.com` already exists, open it. If necessary, ask the administrator to add `sts.amazonaws.com` to its audiences. Continue to step 3c.
3. For a new provider, select **Add provider** → **OpenID Connect**.
4. Enter `https://token.actions.githubusercontent.com` in **Provider URL**.
5. Enter `sts.amazonaws.com` in **Audience**.
6. Leave **Trusted identity propagation** off. This setup needs no Okta configuration.

Compare the two fields with the screenshot before you save.

![The IAM form shows the GitHub provider URL and sts.amazonaws.com as the audience.](screenshots/44-aws-oidc-provider.png)

Select **Add provider**. Make sure that `token.actions.githubusercontent.com` appears under **Identity providers**.

#### 3c. Create the read-only policy

This policy lets the job read one state file and list VPCs and security groups across Ireland. It grants no write access. The job can read the entire state file, even if the first test only requests its size.

1. In **IAM**, open **Policies** → **Create policy** → **JSON**.
2. Copy the policy below into a text editor.
3. Replace `YOUR_BUCKET_NAME` with the bucket name from step 1.
4. Replace `YOUR_ACCOUNT_ID` with the 12-digit AWS account ID that owns the bucket.
5. In the IAM JSON editor, replace the default text with your edited policy.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadDevelopmentStateOnly",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/development/terraform.tfstate",
      "Condition": {
        "StringEquals": {
          "s3:ResourceAccount": "YOUR_ACCOUNT_ID"
        }
      }
    },
    {
      "Sid": "ReadNetworkInventoryInIreland",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeVpcs",
        "ec2:DescribeSecurityGroups"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "eu-west-1"
        }
      }
    }
  ]
}
```

6. Select **Next**.
7. Enter `DriftCTL-GitHubActions-LabRead` as the policy name.
8. Select **Create policy**.
9. Open the new policy and select **Permissions** → **Summary**.

Look for EC2 list access in `eu-west-1` and S3 read access to `development/terraform.tfstate` in your bucket.

![The IAM policy summary shows limited EC2 access in Ireland and read access to the S3 state file.](screenshots/45-aws-oidc-permissions.png)

#### 3d. Get the repository identity for the trust policy

AWS uses the GitHub subject to identify the repository and environment that can use the role. The subject starts with a repository prefix.

If you need to sign in to GitHub CLI, run this command in PowerShell and follow the prompts.

```powershell
gh auth login
```

Replace `OWNER` and `REPOSITORY` with the owner and name of the repository from step 3a. Run this command in PowerShell with repository administrator access.

```powershell
gh api repos/OWNER/REPOSITORY/actions/oidc/customization/sub
```

If `use_default` is `true` and GitHub returns `sub_claim_prefix`, copy that whole value without the quotes. Keep `repo:` and any numbers after `@`. These numbers identify the owner and repository.

If the prefix is absent, ask the administrator to confirm the [subject format](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims) in your repository's OIDC settings. For a default subject, run this command with the same owner and repository to get the names and numeric IDs.

```powershell
gh api repos/OWNER/REPOSITORY --jq '{owner: .owner.login, owner_id: .owner.id, repo: .name, repo_id: .id}'
```

For the immutable format, build `repo:OWNER@OWNER_ID/REPOSITORY@REPO_ID` from those values. For the older name-only format, use `repo:OWNER/REPOSITORY`. Use only the confirmed format. If `use_default` is `false` or you cannot confirm the format, stop. Ask your administrator for the exact subject before creating the role. Never use a wildcard to bypass a mismatch.

#### 3e. Create the role and attach the policy

The [trust policy](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html) controls which GitHub jobs can use the role. The policy from step 3c controls what those jobs can read.

The trust policy accepts any job that meets the repository, environment, branch and audience conditions. It does not restrict access to a specific workflow filename. Review changes to workflows and scripts on the trusted branch.

1. In **IAM**, open **Roles** → **Create role** → **Custom trust policy**.
2. Copy the JSON below into a text editor.
3. Replace `YOUR_ACCOUNT_ID` with the AWS account ID where you added the provider.
4. Replace `YOUR_SUBJECT_PREFIX` with the value from step 3d. Keep `:environment:aws-drift-lab` at the end.
5. Replace `YOUR_BRANCH` with the branch name from step 3a. Keep `refs/heads/` at the start.
6. In the IAM editor, replace the default JSON with your edited trust policy.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "TrustDriftCTLLabWorkflow",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::YOUR_ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "YOUR_SUBJECT_PREFIX:environment:aws-drift-lab",
          "token.actions.githubusercontent.com:ref": "refs/heads/YOUR_BRANCH"
        }
      }
    }
  ]
}
```

7. Select **Next**.
8. Under **Add permissions**, search for `DriftCTL-GitHubActions-LabRead`. Select only that policy.
9. Select **Next**.
10. Enter `DriftCTL-GitHubActions-ReadOnly` as the role name.
11. Review the details and select **Create role**.
12. Open **IAM** → **Roles** → **DriftCTL-GitHubActions-ReadOnly**.
13. Under **Summary**, copy the role ARN for step 3f. This identifier contains `:role/`.
14. Under **Permissions**, make sure that the role lists only `DriftCTL-GitHubActions-LabRead`.
15. Select **Trust relationships** beside **Permissions**.

Under **Trusted entities**, compare `sub` with your repository and environment. For `main`, look for `refs/heads/main` in `ref`. Make sure that `aud` is `sts.amazonaws.com`. The screenshot shows the branch we used for the first test.

![The Trust relationships tab shows the GitHub repository, environment, branch and audience for the role.](screenshots/46-aws-oidc-trust.png)

#### 3f. Save the role and bucket in GitHub

1. In your repository, open **Settings** → **Environments** → **aws-drift-lab**.
2. Under **Environment variables**, select **Add environment variable**.
3. Enter the first name and value from the table. Select **Add variable**.
4. Repeat for the second row.

| Name | Value |
| --- | --- |
| `AWS_ROLE_ARN` | Paste the full role ARN from step 3e. |
| `TF_STATE_BUCKET` | Enter the bucket name alone. Omit `s3://` and the state file path. |

Look for both names under **Environment variables**. Leave **Environment secrets** empty for this lab.

![GitHub lists AWS_ROLE_ARN and TF_STATE_BUCKET under Environment variables and shows no environment secrets.](screenshots/47-github-environment-variables.png)

#### 3g. Prepare the workflow files

Start with a reviewed copy of this project in your own repository. The live workflow needs the files below. Copying the YAML file alone works only for the sample in section 1.

| File or directory | What the job uses it for |
| --- | --- |
| [aws-oidc-test.yml](../.github/workflows/aws-oidc-test.yml) | Tests access without downloading the state file. |
| [aws-lab-scan.yml](../.github/workflows/aws-lab-scan.yml) | Starts the job, requests AWS credentials and uploads clean results. |
| [aws_lab_scan.py](../scripts/aws_lab_scan.py) | Reads the state, queries AWS, runs DriftCTL and verifies the evidence. |
| [slack_notify.py](../scripts/slack_notify.py) | Sends the result to Slack in a separate job. |
| [Terraform provider files](../infra/terraform/aws-lab-scan/) | Install the AWS provider version that reads the lab state. |
| [pyproject.toml](../pyproject.toml), [README.md](../README.md) and [src/driftctl](../src/driftctl/) | Install the scanner from the same revision as the workflow. |

> [!NOTE]
> GitHub can show the role ARN and bucket name in the job log. Use a dedicated test account. Never enter AWS access keys in these variables.

1. Open both YAML files under `.github/workflows/`.
2. Find `jobs.verify.if` in `aws-oidc-test.yml` and `jobs.scan.if` in `aws-lab-scan.yml`.
3. In both conditions, replace `heyohjayy/DriftCTL` with your own `OWNER/REPOSITORY`.
4. If your default branch differs from `main`, replace `refs/heads/main` in both conditions. Keep the `refs/heads/` prefix.
5. In your copy of `aws-lab-scan.yml`, find `schedule` and `cron` above `permissions:`. Leave both lines commented out as shown below.

   ```yaml
     # schedule:
     #   - cron: '17 */6 * * *'
   ```

6. Review the files and save them to your default branch through your usual review process.

GitHub shows [Run workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) when the files reach the default branch and you have write access. A push or pull request starts neither AWS workflow.

#### Move an existing lab to the default branch

If you set up the lab directly on your default branch, continue to [step 3h](#3h-test-aws-access).

If you used a temporary branch, wait until the reviewed files from step 3g reach the default branch. Keep the schedule off.

1. In GitHub, open **Settings** → **Environments** → `aws-drift-lab`.
2. Under **Deployment branches and tags**, select **Edit**. Replace the temporary branch with your default branch and save.
3. Make sure that only the default branch can use this environment. Keep `AWS_ROLE_ARN` and `TF_STATE_BUCKET` unchanged.
4. In AWS, open **IAM** → **Roles** → `DriftCTL-GitHubActions-ReadOnly` → **Trust relationships** → **Edit trust policy**.
5. Find `token.actions.githubusercontent.com:ref`. Replace only its value with `refs/heads/main` or your default branch's full reference.
6. Keep the repository, environment, audience and read-only permissions unchanged. Select [Update policy](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_update-role-trust-policy.html).
7. If you use Slack, make sure that `slack-notifications` allows only the same default branch. Keep the existing webhook.

#### 3h. Test AWS access

1. In GitHub, open **Actions** → **DriftCTL AWS OIDC test** → **Run workflow**.
2. Select the default branch and choose **Run workflow**.
3. Open the new run and select **verify**.
4. Look for `OIDC role verified.`, `Nonempty state object found.` and `Lab VPC and security group found.`

The test checks the role, the size of the S3 object and the network names and tags. It never downloads or parses the state. A passing test proves access, but the scan must still read the state and match its resources.

Compare your result with [our first access test](https://github.com/heyohjayy/DriftCTL/actions/runs/51566757549). If a step fails, [review AWS access](#github-cannot-use-the-aws-role) before continuing.

### Step 4. Run the live AWS lab scan

The [lab script](../scripts/aws_lab_scan.py) downloads `development/terraform.tfstate` and reads it with `terraform show -json`. Before scanning, it requires all of the following.

- The root module contains exactly two managed resources, `aws_vpc.driftctl_example` and `aws_security_group.driftctl_example`. There are no child modules or extra data sources in the state.
- Both resources have `Project=DriftCTLExample` in state. The VPC has the `Name` tag `driftctl-example-vpc`.
- The security group belongs to that VPC and its group name is `driftctl-example-closed-sg`. Both IDs must be valid.

The script queries the two IDs in Ireland. A change to the security group's `Name` tag stays visible because DriftCTL [matches the group by its group name](ARCHITECTURE.md#provider-neutral-data-model). An empty result can indicate a missing resource. An AWS request error stops the scan. The job cannot find extra resources or inspect an existing EC2 instance.

<a name="run-the-scan-again-in-the-driftctl-lab"></a>

#### Start a manual scan

1. In your repository, open **Actions** → **DriftCTL live AWS lab scan** → **Run workflow**.
2. Select the default branch. Leave both Slack boxes clear for the first scan.
3. Select **Run workflow**. Open the new run and select **scan**.
4. Look for a green check beside **Compare the S3 state with the live VPC and security group**.
5. Open **Summary** and find **scan summary**.

If both resources match, look for `Live AWS lab scan: clean` and `Findings: 0`. A green check alone means that the job finished successfully.

The screenshot shows a push to an earlier test branch. For your manual run, compare the counts in the summary.

![GitHub Actions shows a clean live AWS lab scan in Ireland with two expected resources, two live resources, zero findings and one artifact.](screenshots/49-live-aws-clean-summary.png)

For each new scan, use **Run workflow**. [Re-run all jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) uses the original revision and branch. Repeat attempts skip Slack.

### Step 5. Read the scan result

The [first clean run](https://github.com/heyohjayy/DriftCTL/actions/runs/51568434744) reported two expected resources, two live resources and zero findings.

| Result | What to look for |
| --- | --- |
| Clean | The report shows two expected resources, two live resources and zero findings. |
| Drift detected | The summary shows the number of findings. A successful job means that the comparison finished. |
| Failed | Open the failed step. A failed scan cannot establish that the resources match. |

For a clean run, open **Summary** → **Artifacts**. Download `driftctl-aws-lab-<run ID>-<attempt>` within seven days. Extract the ZIP. Match the scan ID in `report.md` to `scan_id` in the `scan` event in `events.jsonl`.

Open `report.md` and look for `No drift detected.` The scan ID changes with each run. The lab uses resource IDs from Terraform state, so `Active tag scope` shows `None`.

![DriftCTL report showing two expected resources, two live resources and no drift.](screenshots/48-live-aws-clean-report.png)

[Readers of a public repository can download its artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts). The lab publishes only verified clean files. If the scan finds drift, the summary shows counts only. The runner deletes the temporary state, inventory and detailed findings after the scan.

After a clean scan, you can skip the tag test and [connect Slack](#step-7-send-a-live-aws-result-to-slack). If you already tested alerts on the default branch, [review the six-hour schedule](#step-8-monitor-the-aws-lab-every-six-hours).

### Step 6. Test a tag change and restore it

Use this optional test only on the lab security group. Keep the GitHub role read-only. The operator needs permission to change the `Name` tag and restore its original value.

<details>
<summary>Grant temporary permission to change only the Name tag on the lab security group</summary>

1. As the administrator, open **IAM** → **IAM users** → **driftctl-lab-admin** → **Permissions**.
2. Select **Add permissions** → **Create inline policy** → **JSON**. For a centrally managed role, request equivalent temporary access instead.
3. Paste the policy below. Replace `YOUR_ACCOUNT_ID` and `YOUR_GROUP_ID` with the account ID and full `sg-` ID from step 2.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "TestAndRestoreOnlyTheLabGroupNameTag",
      "Effect": "Allow",
      "Action": "ec2:CreateTags",
      "Resource": "arn:aws:ec2:eu-west-1:YOUR_ACCOUNT_ID:security-group/YOUR_GROUP_ID",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Project": "DriftCTLExample",
          "aws:ResourceTag/Purpose": "read-only-drift-scan-demo",
          "aws:RequestTag/Name": [
            "driftctl-tag-test",
            "driftctl-example-closed-sg"
          ]
        },
        "ForAllValues:StringEquals": {
          "aws:TagKeys": ["Name"]
        }
      }
    }
  ]
}
```

4. Select **Next**. Name the policy `DriftCTL-Lab-NameTagTest`.
5. Make sure that the resource names only the lab security group. Select **Create policy**.
6. Look for the policy on the operator's **Permissions** tab. [Remove it](#remove-the-temporary-iam-policy) after the test, even if the scan fails.

</details>

#### Change the tag and look for one finding

1. In the AWS console, open **EC2** in **Europe (Ireland)** and select **Security Groups**.
2. Select `driftctl-example-closed-sg` in the lab VPC. Record its group ID.
3. Open **Tags** and select **Manage tags**.
4. Make sure that the `Name` tag is `driftctl-example-closed-sg`. If the value differs, stop and check the group ID.
5. Change only the `Name` tag to `driftctl-tag-test` and save. Leave the network rules and Terraform files unchanged.
6. [Run the scan again](#start-a-manual-scan) and open **Summary**.

Look for `drift detected` and one finding. Both resources still exist. GitHub shows **Success** because the scan completed. The job keeps the detailed finding private.

![GitHub Actions attempt 2 reports two expected resources, two live resources, one finding and no public artifact.](screenshots/50-live-aws-tag-drift.png)

#### Restore the tag and remove temporary access

Restore the tag even if the scan fails.

1. Find the security group by the ID you recorded.
2. Open **Tags** and select **Manage tags**.
3. Set `Name` back to `driftctl-example-closed-sg` and save.
4. [Run the scan again](#start-a-manual-scan) and open **Summary**.

Look for `clean`, zero findings and one artifact.

![GitHub Actions attempt 3 reports two expected resources, two live resources, zero findings and one artifact.](screenshots/51-live-aws-clean-after-restore.png)

##### Remove the temporary IAM policy

If you added a temporary inline policy for this test, [remove it from the lab user](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_manage-attach-detach.html) after restoring the tag.

1. In **IAM**, open **IAM users** and select the lab operator, `driftctl-lab-admin`.
2. On the **Permissions** tab, select only the checkbox beside the temporary policy. We named ours `DriftCTL-Lab-NameTagTest`.
3. Select **Remove**. Make sure that the dialog lists only the test policy.
4. Select **Remove** again. Leave the other policies in place. Make sure that the test policy disappears from the list. For centrally managed access, ask the administrator to withdraw the temporary grant.

### Step 7. Send a live AWS result to Slack

Use this option for a real lab scan. The `scan` job reads AWS. A separate `notify` job sends the result to Slack. It receives no AWS credentials, state file, resource IDs or tag values.

#### 7a. Limit Slack access to the default branch

1. If you already connected Slack for the sample, reuse the same channel and webhook. Otherwise, complete [the Slack setup](#step-3-connect-slack-optional).
2. In your repository, open **Settings** → **Environments** → `slack-notifications`.
3. Under **Environment secrets**, make sure that `SLACK_WEBHOOK_URL` appears. Leave `aws-drift-lab` unchanged.
4. Under **Deployment branches and tags**, make sure that **Selected branches and tags** is active.
5. Make sure that the only allowed branch is the default branch from step 3a.
6. If a temporary lab rule remains, select **Remove** beside that rule. Keep the default branch rule and webhook.

Other workflows on an allowed branch can request the same [environment secret](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

#### 7b. Start one scan with Slack delivery

These options apply to one manual run. [Scheduled scans](#step-8-monitor-the-aws-lab-every-six-hours) report clean results, drift and failures automatically.

1. Open **Actions** → **DriftCTL live AWS lab scan** → **Run workflow**.
2. Choose the branch from step 3a.
3. Select **Send live AWS drift and failure alerts to Slack**.
4. For the first test, select **Also send a confirmation when the live scan is clean**.
5. Select **Run workflow**. For later runs, clear the second box to receive only drift and failure alerts.

<details>
<summary>Start a new run with GitHub CLI</summary>

Open PowerShell in your local copy of the lab repository. Run this command to make sure that you selected the correct repository and default branch.

```powershell
gh repo view --json nameWithOwner,defaultBranchRef
```

Compare `nameWithOwner` and the branch name with [step 3g](#3g-prepare-the-workflow-files). If either differs, stop.

Choose one row before you run the command below.

| Goal | `send_slack` | `notify_clean` |
| --- | --- | --- |
| Send a message even when the scan is clean | `true` | `true` |
| Send only drift and failure alerts | `true` | `false` |
| Run the recovery scan without a message | `false` | `false` |

For the first clean test, run this command in the same PowerShell window. For another test, first change the two values to match the table. If your default branch differs, replace `main`.

```powershell
gh workflow run aws-lab-scan.yml --ref main -f send_slack=true -f notify_clean=true
```

Open the link that GitHub CLI returns or find the new run under **Actions** → **DriftCTL live AWS lab scan**.

</details>

#### 7c. Confirm delivery

1. In GitHub Actions, open the run from step 7b and select **Summary**.
2. For the clean test, look for a green check mark beside both `scan` and `notify`.

   In [our lab run](https://github.com/heyohjayy/DriftCTL/actions/runs/51577794885), both jobs succeeded. GitHub also saved the clean report and audit log in one artifact.

   ![GitHub Actions shows green check marks beside scan and notify and one artifact for the clean run.](screenshots/52-live-aws-slack-workflow.jpg)

3. Select `notify` → **Send one live AWS lab result to Slack**.
4. Look for `Slack confirmed delivery of the live AWS lab notification.`
5. Open the Slack channel you chose in step 7a.
6. For the clean test, look for `DriftCTL | AWS lab clean`. The message lists two expected resources, two live resources and zero findings. New messages also show the GitHub run number and say `No drift detected.`

   ![DriftCTL reports zero findings in Ireland and links to the report, audit log and GitHub run.](screenshots/53-live-aws-slack-clean.jpg)

7. In the Slack message, select **View workflow run**. Make sure that the link opens the run from step 7b.
8. Compare the counts in Slack with the scan summary in GitHub.

| Slack heading | What to expect |
| --- | --- |
| AWS lab clean | Two expected resources, two live resources and zero findings. The download link opens the clean report and audit log. |
| AWS LAB DRIFT DETECTED | Resource and finding counts with a link to the run. Detailed findings stay private. |
| AWS LAB RUN FAILED | A link to the run. Open the failed step before you use any results. |

GitHub skips Slack on repeat attempts of the same run. If delivery fails, [check the channel and the job log](#slack-notification-errors) before you start a new run.

##### Test a live drift alert (optional)

If you skip this test, [review the schedule](#step-8-monitor-the-aws-lab-every-six-hours).

Use only the lab security group. Make sure that the lab operator can change and restore its `Name` tag. If you removed that permission in step 6, ask your AWS administrator to grant it again for this test.

1. Follow [steps 1 to 5 of the tag test](#change-the-tag-and-look-for-one-finding). Stop after you save `driftctl-tag-test`.
2. Start a new run from [step 7b](#7b-start-one-scan-with-slack-delivery). Select only **Send live AWS drift and failure alerts to Slack**. **Re-run all jobs** skips Slack.
3. Open your Slack channel. Find `AWS LAB DRIFT DETECTED`. Look for `Expected: 2 | Live: 2 | Findings: 1`.

   In `#drift-alerts`, the lower message shows the drift alert. The clean message above it came from an earlier test.

   ![The Slack alert shows one finding in Ireland and a View workflow run link.](screenshots/54-live-aws-slack-drift.png)

4. In the alert, select **View workflow run**. Open **Summary** and compare the counts with Slack.

   In [our drift run](https://github.com/heyohjayy/DriftCTL/actions/runs/51593665988), `scan` and `notify` both succeeded. DriftCTL found one change and Slack accepted the alert. The workflow keeps the details private, so **Artifacts** shows no download.

   ![GitHub Actions shows one finding, two successful jobs and no artifact.](screenshots/55-live-aws-drift-workflow.png)

##### Restore the lab after the Slack test

Restore the original tag even if the scan fails or Slack receives no message.

1. In Ireland, open **EC2** → **Security Groups**. Find the security group by the ID you recorded.
2. Open **Tags** → **Manage tags**. Set `Name` back to `driftctl-example-closed-sg` and save.
3. If you added a temporary IAM policy, [remove it from the lab user](#remove-the-temporary-iam-policy).
4. Start a new scan from [step 7b](#7b-start-one-scan-with-slack-delivery). Leave both Slack boxes clear. If you use GitHub CLI, set `send_slack=false` and `notify_clean=false`.
5. Open **Summary**. Look for `clean`, zero findings and one artifact with the report and audit log.

   In [our recovery run](https://github.com/heyohjayy/DriftCTL/actions/runs/51593934811), GitHub skipped `notify` because we turned Slack off. The workflow sent no second message.

   ![GitHub Actions shows zero findings, a skipped notify job and one clean artifact.](screenshots/56-live-aws-clean-after-slack-test.png)

### Step 8. Monitor the AWS lab every six hours

> [!IMPORTANT]
> The live schedule is off on `main`. You can still [run a manual scan](#step-4-run-the-live-aws-lab-scan). To enable the schedule in your repository, complete step 8a first.

The [current live workflow](../.github/workflows/aws-lab-scan.yml) reads the same two AWS resources as a manual scan. GitHub can run it while your computer is off. The sample schedule and `DRIFTCTL_SAMPLE_SLACK` setting have no effect on this workflow.

If you copied [the workflow from version 1.2.0](https://github.com/heyohjayy/DriftCTL/blob/v1.2.0/.github/workflows/aws-lab-scan.yml), scheduled clean scans stay silent. For clean confirmations, follow [step 3g](#3g-prepare-the-workflow-files) with the current workflow and its matching scripts from `main`. Updating the local Python package alone leaves your workflow unchanged.

| Result | What appears in GitHub | What goes to Slack |
| --- | --- | --- |
| Clean | Zero findings. The report and audit log stay available for seven days. | One confirmation with `No drift detected.`, the counts and links to the download and run. |
| Drift detected | The summary shows counts. Detailed findings stay private. | One alert with counts and a link to the run. |
| Scan failed | The failed step shows where the scan stopped. | One failure alert with a link to the run. |

Each message includes the GitHub run number. Use it to match a Slack message to the scan in **Actions**. Manual scans also use run numbers, so a gap alone does not prove that a scheduled scan was missed.

Each new scan can report the same unresolved drift. GitHub skips delivery for canceled runs, skipped scans and repeat attempts of the same run.

#### 8a. Prepare the default branch

1. Make sure that the [workflow files](#3g-prepare-the-workflow-files) are on your default branch, usually `main`.
2. If you tested on a temporary branch, [move access to the default branch](#move-an-existing-lab-to-the-default-branch).
3. Run the [access test](#3h-test-aws-access) and the [manual scan](#step-4-run-the-live-aws-lab-scan) on that branch.
4. Look for two expected resources, two live resources and zero findings. Investigate any differences before continuing.
5. [Connect Slack and send one clean confirmation](#step-7-send-a-live-aws-result-to-slack). Make sure that it reaches the correct channel. If the webhook is missing, the alert job will fail.
6. In your copy of `.github/workflows/aws-lab-scan.yml`, make sure that the two lines above `permissions:` match this example.

   ```yaml
     # schedule:
     #   - cron: '17 */6 * * *'
   ```

Leave both `#` symbols in place until you want monitoring to start. Manual scans remain available.

#### 8b. Turn on the schedule when ready

1. In GitHub, open [aws-lab-scan.yml](../.github/workflows/aws-lab-scan.yml) in your own repository. Select the pencil icon.
2. Replace the two commented lines from step 8a with the lines below. Align `schedule` with `workflow_dispatch` under the existing `on:` key.

   ```yaml
     schedule:
       - cron: '17 */6 * * *'
   ```

3. Keep `workflow_dispatch` and its inputs. Leave the separate sample workflow unchanged.
4. Review the change and save it to your default branch through your usual review process.

The `cron` line sets four daily start times in UTC. If your clocks change for daylight saving time, your local scan times will change too.

| Time zone | First scan | Second scan | Third scan | Fourth scan |
| --- | --- | --- | --- | --- |
| UTC | 00:17 | 06:17 | 12:17 | 18:17 |
| West Africa Time (UTC+1) | 01:17 | 07:17 | 13:17 | 19:17 |

Minute 17 avoids the start of the hour, when GitHub is often busy. [Scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) can start late or be dropped during heavy load.

#### 8c. Verify the first scheduled scan

1. After the next start time, open **Actions** → **DriftCTL live AWS lab scan**.
2. Look for the **Schedule** event on the default branch. A manual run does not confirm the schedule.
3. Open **Summary** and compare the counts with your last manual scan.
4. Open `notify` and look for `Slack confirmed delivery of the live AWS lab notification.`
5. In Slack, match the run number to GitHub. For a clean scan, look for `No drift detected.` and the download link.

   [Screenshot 57](screenshots/README.md#57---scheduled-aws-scan-in-slack) shows three scheduled results in `#drift-alerts`. Run #15 arrived at 22:56 on December 26, 2026. Runs #16 and #17 arrived at 06:52 and 14:27 on December 27. All times are West Africa Time (WAT).

   ![Slack shows three clean AWS lab scans in #drift-alerts. Runs #15, #16 and #17 each reported two expected resources, two live resources and zero findings.](screenshots/57-scheduled-aws-scan-slack.png)

   Select **View workflow run** under a message to open its GitHub run. The [delivery log](VALIDATION.md#scheduled-aws-scans-and-slack-delivery) shows how actual times can differ from the six-hour schedule.

6. If a message is missing, look for the run in GitHub first. A scan that never starts cannot send a message. If the run exists, [check Slack delivery](#slack-notification-errors).

<details>
<summary>List scheduled scans with GitHub CLI</summary>

From your local repository, run this command in PowerShell to see the last four scheduled runs.

```powershell
gh run list --workflow aws-lab-scan.yml --event schedule --limit 4 --json startedAt,headBranch,status,conclusion,url
```

Look for your default branch and the start time under `startedAt`. Open the returned `url` to read the scan summary. If the list is empty, see [scheduling errors](#scheduling-errors).

</details>

#### 8d. Pause monitoring

1. Open `.github/workflows/aws-lab-scan.yml` and restore the two commented lines from step 8a.
2. Keep `workflow_dispatch` unchanged. Save the reviewed change to your default branch.
3. Open **Actions** and make sure that **Run workflow** remains available. Review any runs already in progress.

Pausing the schedule leaves AWS resources and access in place. For a disposable lab, wait for active runs to finish. Follow the [lab cleanup procedure](VALIDATION.md#remove-a-disposable-terraform-lab) in the original directory with the same backend and workspace.

The S3 bucket, GitHub environments and IAM policies are separate from the two Terraform resources. [Retire temporary access](VALIDATION.md#retire-temporary-access) after cleanup. Ask the administrator to handle retained state versions according to your policy. Leave shared providers, roles and webhooks in place.

<a name="troubleshooting"></a>

## 3. Troubleshooting

### Sample workflow errors

A clean scan returns exit code `0`. Drift returns `2`. The workflow accepts drift only when the report and audit log support the result. A scanner error returns `1`. Invalid arguments can also return `2` without a valid report.

| Symptom | What to do |
| --- | --- |
| No **Run workflow** button | Make sure that the file is under `.github/workflows/` on the default branch. Check [Actions access and write permissions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow). |
| GitHub cannot find `pyproject.toml` or `scripts/offline_monitor.py` | Use the [example for your repository](../examples/drift-monitor.yml). Keep both DriftCTL checkout settings intact. |
| `SCAN FAILED` | Open the scan step. If you chose `failure`, compare the result with the [intentional failure example](#recognize-an-intentional-failure). Otherwise, inspect the input or evidence error. |
| `WORKFLOW FAILED` | Find the first failed step outside the scan. If the tests failed, fix them before you repeat the scan. |

### GitHub cannot use the AWS role

If AWS denies `AssumeRoleWithWebIdentity`, compare the role ARN, subject, branch and audience with [step 3](#step-3-configure-github-authentication-with-aws). Make sure that the job uses `environment: aws-drift-lab` and has `id-token: write` permission. Keep the branch rule in place.

### Live lab scan errors

| Symptom | What to do |
| --- | --- |
| The live workflow or **Run workflow** button is missing | Make sure that the workflow file is on the default branch and you have write access. [Review step 3g](#3g-prepare-the-workflow-files). |
| GitHub skipped the live scan | Compare the repository and branch in `jobs.scan.if` with the run. Start a new manual run on the default branch. |
| Terraform cannot read the state | Make sure that the key matches the role policy and the bucket belongs to the role account. Use the locked provider for Linux. |
| The role test passes but the scan cannot identify the lab | Compare the exact [state requirements](#step-4-run-the-live-aws-lab-scan) with your project. A nonempty file alone is insufficient. Never overwrite an existing state file to make the test pass. |
| No artifact after a live run | Open the summary. The lab uploads evidence only for a clean scan. A failed job or detected drift produces no download. |

### AWS authentication errors

For an IAM Identity Center profile, renew the session with `aws sso login --profile YOUR_OPERATOR_PROFILE`. Replace the placeholder with the assigned name.

For the example IAM user, if the session expires or the ARN ends in `:root`, run these commands in PowerShell.

```powershell
aws logout --profile driftctl-lab
aws login --profile driftctl-lab --region eu-west-1
```

In the browser, select the account card labeled `driftctl-lab-admin`. If you only see `root`, choose **New sign-in** and sign in as the IAM user.

Run this command in the same PowerShell window to display the identity that Terraform will use.

```powershell
aws sts get-caller-identity --profile driftctl-lab-tf --region eu-west-1 --query Arn --output text
```

Make sure that the ARN ends in `:user/driftctl-lab-admin`. If the profile does not exist, complete [the PowerShell setup](#connect-powershell-to-the-lab-account) first.

### Terraform state errors

| Symptom | What to do |
| --- | --- |
| S3 returns `AccessDenied` | Compare the bucket name and key in `backend.tf` with the operator's policy. Make sure that you use the correct profile. Keep public access blocked. |
| Terraform asks to migrate state | Stop. The new lab instructions assume an empty directory. Locate your existing state before you change backends. |
| No state file after the test plan | An empty lab can produce no state file. Look again after the first approved apply. Do not upload a blank file. |

### Slack notification errors

| Symptom | What to do |
| --- | --- |
| GitHub skipped `notify` for the lab | Check whether the scan was canceled, skipped or a repeat attempt. For a manual clean confirmation, [select both boxes](#7b-start-one-scan-with-slack-delivery). For a scheduled run, compare your `notify` condition with the [current workflow](../.github/workflows/aws-lab-scan.yml). |
| GitHub blocked `notify` | Review the default branch rule in [step 7a](#7a-limit-slack-access-to-the-default-branch). Keep the AWS role unchanged. |
| GitHub skipped `notify` for a sample | For manual runs, repeat [step 4](#step-4-send-test-notifications) on the default branch. For `clean`, select both boxes. For [scheduled samples](#optional-schedule-the-sample-scan-every-six-hours), set `DRIFTCTL_SAMPLE_SLACK` to `true`. |
| Missing or invalid webhook | Make sure that `slack-notifications` contains the environment secret `SLACK_WEBHOOK_URL` for your channel. |
| Slack delivery failed or remains uncertain | Look in the channel before you retry. The sender makes one attempt to avoid duplicates. For the live lab, only clean scans offer a download. |

### Scheduling errors

| Symptom | What to do |
| --- | --- |
| Only the clean sample runs | The [sample schedule](#optional-schedule-the-sample-scan-every-six-hours) reads sample files. For live AWS monitoring, use [step 8](#step-8-monitor-the-aws-lab-every-six-hours) in `aws-lab-scan.yml`. |
| No scheduled run appears | Look on the default branch. If both lines still start with `#`, the schedule is off. If enabled, compare the indentation with step 8b and allow for delays. |
| A run waits for approval | Review the environment's protection rules with your administrator. Keep the branch restrictions in place. |
| Runs stopped in a public repository | [GitHub disables scheduled workflows after 60 days without repository activity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). If you still want monitoring, open **Actions**, select the workflow and choose **Enable workflow**. |

### Report and audit log errors

| Symptom | What to do |
| --- | --- |
| No download link for a sample | Inspect the upload, download and comparison steps. If the first download fails, the workflow waits ten seconds and retries once by artifact ID. |
| No download link for a live scan | Only a verified clean scan produces an artifact. For drift, compare the summary with the two lab resources in your private AWS account. |
| The ZIP link no longer works | Sign in to GitHub with read access. If the artifact expired, start a new run. |

The intentional `failure` scenario produces no report or audit log. Open the failed run and compare it with the [failure example](#recognize-an-intentional-failure).
