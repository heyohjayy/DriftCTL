# Run DriftCTL with GitHub Actions

Use the sample workflow to try DriftCTL without AWS, or prepare your own infrastructure for live monitoring. You can skip the sample if you already use Terraform.

| Goal | Where to start |
| --- | --- |
| Try a scan and see a Slack alert without AWS | [Run a dry scan with sample data](#1-run-a-dry-scan-with-github-actions) |
| Prepare to monitor your own Terraform-managed resources | [Set up live AWS monitoring](#2-monitor-live-aws-infrastructure-every-six-hours). Remote state setup is available. The live workflow is still in development. |
| Find out why a run failed or a message did not arrive | [Troubleshooting](#3-troubleshooting) |

## 1. Run a dry scan with GitHub Actions

A dry scan uses sample files for both Terraform and AWS. It never reads your infrastructure. Start the scan in your browser and download the report and audit log from GitHub. You can also send a test message to Slack.

### What the scan compares

DriftCTL compares [expected.json](../tests/fixtures/monitor/expected.json), a sample of Terraform state, with a file that represents AWS. For example, [clean.json](../tests/fixtures/monitor/clean.json) matches the expected state. [critical.json](../tests/fixtures/monitor/critical.json) simulates public SSH access. [mixed.json](../tests/fixtures/monitor/mixed.json) contains three differences.

Choose one scenario. You do not need to copy the JSON files or run every scenario. The [sample results](#step-5-compare-your-results-with-the-screenshots) show what to expect.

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

1. Open the [standalone workflow file](../examples/drift-monitor.yml) in the DriftCTL repository. Review the instructions before you copy them.
2. Select the copy icon beside **Raw** to copy the entire file.
3. Open **your own repository** on GitHub. Select **Code** â†’ **Add file** â†’ **Create new file**.
4. In **Name your file**, enter `.github/workflows/drift-monitor.yml`. GitHub uses the slashes to create any missing folders. If that file already exists, use `.github/workflows/driftctl-sample.yml` to keep your existing workflow.
5. Paste the entire file into the editor. Leave the schedule off and keep both DriftCTL source settings unchanged.

   <details>
   <summary>Which two lines keep the schedule off?</summary>

   Find these lines just above `permissions:`. The example already includes both `#` symbols.

   ```yaml
     # schedule:
     #   - cron: '17 */6 * * *'
   ```

   A `#` marks a comment, so GitHub ignores the rest of that line. If the symbols are missing, replace those two lines with the block above. Keep the spaces as shown. You can still start a scan manually. You can [schedule the sample](#optional-schedule-the-sample-scan-every-six-hours) later.

   </details>

   <details>
   <summary>Which repository and ref lines do I keep?</summary>

   Search the file for `actions/checkout@v7`. These two lines appear under `with:` in both the `monitor` and `notify` jobs.

   ```yaml
             repository: heyohjayy/DriftCTL
             ref: 1b9fad7f22230c56d13d807beb72e3e319dbf977
   ```

   Keep both copies exactly as shown. The `repository` value tells GitHub where to fetch DriftCTL. Your own repository holds the workflow file.

   The `ref` value is a commit ID, a unique identifier for a saved version of the code. It keeps the scan and Slack notification code on the same version, even when DriftCTL changes. You do not need to open the commit or copy its files.

   </details>

6. Select **Commit changes**. If your team uses pull requests, merge the change into your default branch before continuing.

### Step 2. Run your first scan

1. In your repository, open **Actions** â†’ **DriftCTL sample scan**.
2. Select **Run workflow**. Choose your default branch.
3. Choose `clean`. Leave both Slack boxes clear.
4. Select **Run workflow** again. Open the new run and select **Summary**.
5. Find `Clean (exit 0)` and `No alert.` The `monitor` job passes and GitHub skips `notify`.
6. Select **Download verified reports and audit logs**. Extract the ZIP and open `clean/report.md`.
7. Look for `No drift detected.` Open `clean/events.jsonl` and match its first `scan_id` to the report.

To see a finding without Slack, repeat the run with `mixed`. GitHub displays the alert preview in the summary.

<details>
<summary>Run the mixed sample from a terminal with GitHub CLI</summary>

If you use the browser steps above, skip this section. To use the terminal, install GitHub CLI if needed. Open a terminal in your local copy of the repository where you added the workflow.

If you have not signed in to GitHub CLI, run this command and follow the prompts.

```shell
gh auth login
```

Run the next command to start the mixed sample. If you chose `driftctl-sample.yml` in step 1, replace `drift-monitor.yml` with that filename.

```shell
gh workflow run drift-monitor.yml -f scenario=mixed -f send_slack=false -f notify_clean=false
```

The scan runs on your default branch and sends no Slack message. Open **Actions** in your repository to see the result.

</details>

### Step 3. Connect Slack (optional)

If you want Slack alerts, complete these three steps once. Otherwise, skip to [the sample results](#step-5-compare-your-results-with-the-screenshots) or [the optional schedule](#optional-schedule-the-sample-scan-every-six-hours).

<details>
<summary>3a. Create a private Slack channel</summary>

1. Open Slack on your computer. Select **+** in the sidebar, then **Channel**.
2. If Slack offers templates, select **Blank channel**.
3. Enter a name such as `drift-alerts`. Choose **Private** and select **Create**.
4. Invite the people who need the alerts. If you use an existing private channel, join it before continuing.

If you cannot create a channel, ask your workspace owner for help. See [Slack's channel instructions](https://slack.com/help/articles/201402297-Create-a-channel).

</details>

<details>
<summary>3b. Create a Slack app and connect it to the channel</summary>

A webhook is a secret URL that lets the app post to one channel. Keep it out of code, screenshots and logs.

1. Open [Your Apps](https://api.slack.com/apps) and sign in to your workspace.
2. Select **Create New App** â†’ **Pick features** â†’ **Continue**. If Slack shows **From scratch**, select that option.
3. Name the app `DriftCTL`. Select the workspace that contains your channel, then select **Create App**.
4. In the app settings, open **Incoming Webhooks**. Turn on **Activate Incoming Webhooks**.
5. Select **Add New Webhook to Workspace**. Choose your private channel and authorize the app.
6. Under **Webhook URLs for Your Workspace**, copy the URL for that channel. Paste it only into the secret in step 3c.

If you already have an app, open it and start at item 4. If Slack requires approval, ask your workspace administrator to approve the app. See [Slack's webhook guide](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/).

</details>

<details>
<summary>3c. Store the webhook in your GitHub repository</summary>

1. Open your repository on GitHub. Select **Settings** â†’ **Environments** â†’ **New environment**.
2. Enter `slack-notifications` and select **Configure environment**. If the environment already exists, open it.
3. Under **Deployment branches and tags**, choose **Selected branches and tags**.
4. Select **Add deployment branch or tag rule**. Choose **Branch** and enter your exact default branch name, for example `main`.
5. Save the rule. Keep access limited to that branch.
6. Under **Environment secrets**, select **Add environment secret**.
7. Enter `SLACK_WEBHOOK_URL` as the name. Paste the webhook URL into the value field and select **Add secret**.
8. Make sure that GitHub lists the secret name under `slack-notifications`.

Only the delivery job uses this secret. If **Environments** is missing, ask an administrator to check your [GitHub plan and permissions](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments). You can still use the GitHub preview without Slack.

</details>

### Step 4. Send test notifications

1. Return to **Actions** and open the workflow from step 2.
2. Select **Run workflow** on your default branch. Choose `mixed`.
3. Select **Send this test notification to Slack**. Leave **Include a confirmation when the scan is clean** clear.
4. Start the run. Make sure that both `monitor` and `notify` pass.
5. Open your Slack channel. Look for one message with `Test` and `CRITICAL DRIFT DETECTED` in the heading.
6. Select **Download report and audit log**. Compare the three findings with `mixed/report.md`.

For a green confirmation, choose `clean` and select both boxes. For drift alerts, only the first box is necessary. Each manual run sends at most one message.

<a name="6-compare-your-results-with-the-screenshots"></a>

### Step 5. Compare your results with the screenshots

These screenshots show sample runs in the DriftCTL Slack channel. Expand any example to see what the message contains. You can skip the extra runs.

| Scenario | What changed | Result |
| --- | --- | --- |
| `clean` | Nothing changed | No alert by default |
| `minor` (folder `ordinary`) | The Owner tag changed from platform to operations | Minor, informational |
| `moderate` | A new rule allows TCP port 443 from `10.0.0.0/8` | Moderate, review required |
| `severe` | The expected security group is missing | Severe, urgent review |
| `critical` | A new rule allows SSH on port 22 from any IPv4 address | Critical, immediate attention required |
| `mixed` | Public SSH, an extra group, and a changed tag | One critical alert with all three findings |
| `failure` (manual only) | Invalid inventory file | Scan failed, investigation required |

Each drift alert shows the resource, change, expected and current values, and recommended action.
The engineer decides what to change. DriftCTL never applies the recommendation.

<details>
<summary>Clean scan with both Slack options selected</summary>

Look for one expected resource, one live resource and zero findings. The message links to the report and the workflow run.

![Slack confirms one expected resource, one live resource and zero findings.](screenshots/31-sprint4a2-slack-clean-confirmation.png)

</details>

<details>
<summary>Compare the minor and moderate alerts</summary>

Run `minor`, then `moderate`. Look for the change to the Owner tag in the first message.
The second message shows the new rule for TCP port 443.

![Slack shows a minor ownership change and a moderate inbound rule change.](screenshots/32-sprint4a2-slack-minor-moderate-drift.png)

</details>

<details>
<summary>Compare the severe and critical alerts</summary>

Run `severe`, then `critical`. The first message identifies the missing security group.
The second message shows SSH access from any IPv4 address. Use its download link to open the critical report below.

![Slack shows a missing security group and public SSH access in two separate scans.](screenshots/33-sprint4a2-slack-severe-critical-drift.png)

</details>

#### Check multiple findings in one message

Run `mixed`. DriftCTL uses the highest severity for the heading and lists all three findings in one message.

1. `DRIFT-0002` shows critical drift on `public-ssh`.
2. `DRIFT-0001` shows moderate drift on `extra-group`.
3. `DRIFT-0003` shows minor drift on `monitor`.

![One Slack message lists critical, moderate and minor drift in order of severity.](screenshots/35-sprint4a2-slack-mixed-severity-drift.png)

Select **Download report and audit log**. Match the three IDs in Slack to the entries in `mixed/report.md`.
The IDs stay the same when DriftCTL sorts the findings.

#### Read the report and audit log

1. Run `critical` and download the ZIP from the summary or the Slack alert.
2. Extract the ZIP. Open `critical/report.md` and find `DRIFT-0001`.
3. Compare the expected and current rules. The sample allows SSH from any IPv4 address on port 22.
4. Read the recommended action and the approval requirement. DriftCTL leaves the decision to you.
5. Open `critical/events.jsonl`. Match the first `scan_id` to the report. Each line records one event.

![The critical report shows port 22 open to any IPv4 address and lists the steps for review.](screenshots/34-sprint4a2-critical-drift-report.png)

GitHub stores the ZIP as a downloadable file called an artifact. The workflow requests seven days of storage. It compares the downloaded files with the originals before it adds the link to the summary.

#### Recognize an intentional failure

Run `failure` last with Slack delivery enabled. This sample contains invalid data. Expect a red `monitor` job and a green `notify` job. Select **View workflow run** to inspect the error. This test produces no report or audit log.

![Slack reports the intentional scan failure and links to the workflow run.](screenshots/36-sprint4a2-slack-scan-failure.png)

<a name="5-run-the-sample-every-six-hours-optional"></a>

### Optional. Schedule the sample scan every six hours

> [!NOTE]
> The schedule is off by default. It repeats the same clean test four times a day and uses GitHub Actions minutes.
> It cannot tell you whether your AWS environment changed.

1. Open the workflow file you added in step 1. Select the pencil icon to edit it.
2. Find `# schedule:` and the `#   - cron:` line just above `permissions:`. Replace both lines with the block below.
3. Keep `schedule` aligned with `workflow_dispatch` under the existing `on:` key.

```yaml
  schedule:
    - cron: '17 */6 * * *'
```

4. Save the change to the default branch through your normal review process.
5. After the next scheduled time, open **Actions** â†’ **DriftCTL sample scan**.
6. Find a run with the event **Schedule**.
7. Open the run and download the ZIP as in [step 2](#step-2-run-your-first-scan).

GitHub requests runs at 00:17, 06:17, 12:17 and 18:17 UTC. [Scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) use the default branch and can start late.

<details>
<summary>Send scheduled sample results to Slack or turn them off</summary>

Manual checkboxes apply to one run. Scheduled runs save reports in GitHub and skip Slack by default.

1. Complete step 3 and test delivery in step 4.
2. In your repository, open **Settings** â†’ **Secrets and variables** â†’ **Actions** â†’ **Variables**.
3. Select **New repository variable**. Name it `DRIFTCTL_SAMPLE_SLACK` and enter `true` as the value.
4. Select **Add variable**. Expect a test confirmation or a failure alert on the next scheduled run.

Store only `true` or `false` in this variable. Keep the secret URL in the environment from step 3c.

To silence scheduled messages, set the variable to `false`. To stop scheduled runs, comment out both schedule lines again. Manual runs remain available.

</details>

<details>
<summary>For DriftCTL contributors only</summary>

In the DriftCTL repository, use [Drift monitor (offline)](../.github/workflows/drift-monitor.yml). It reads the files from this repository. On a pull request that changes monitor files, open **Checks** and select **monitor**. The summary shows six sample scans. Pull requests never send Slack messages. The optional schedule applies only to the [standalone sample workflow](../examples/drift-monitor.yml).

</details>

## 2. Monitor live AWS infrastructure every six hours

> [!IMPORTANT]
> You can prepare remote state now. The live GitHub Actions workflow and its six-hour schedule are still in development.
> The sample workflow always reads sample files, even if you configure S3 or turn on its schedule.

### How live monitoring works

The planned workflow will run every six hours on GitHub. It will read Terraform state and request the current resource settings from AWS. DriftCTL will compare the two, save a report and audit log, and send alerts to Slack if you enable them.

You can skip the dry scan. To [scan your AWS resources from your computer](USAGE.md#6-choose-your-first-scan) today, follow option C in the usage guide.

### Why live scans need access to Terraform state

Terraform state records the resources that Terraform manages and their last recorded values. A live scan compares that record with what AWS reports now. The `.tf` files describe what you want, which can include changes that you have not applied.

A GitHub-hosted runner is a temporary computer that runs your workflow. It cannot read a state file stored only on your laptop. With remote state, the planned workflow can read the same record as your team, even when your laptop is off.

### Why we use a private S3 bucket

A backend is where Terraform stores state. We chose S3 for this lab because it supports version history and Terraform file locks. Version history lets an administrator recover an earlier state. A lock prevents two Terraform runs from writing at the same time.

Keep the bucket private. [State can contain passwords and other sensitive values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data). Keep raw state out of Git, workflow logs, artifacts, and Slack. See [how the planned live scan works](ARCHITECTURE.md#remote-state-and-live-monitoring).

### How to reuse an existing remote backend

| Where is your state? | What to do |
| --- | --- |
| On your computer | You can [scan locally](USAGE.md#6-choose-your-first-scan). For automation, plan a separate migration with your team. |
| In an existing remote backend | Reuse it if the runner can sign in and read the correct state with Terraform. Use the same Terraform directory and workspace. You can skip the S3 setup. |
| No state yet | [Set up a private S3 bucket](#set-up-private-s3-state-for-a-new-lab) before you create resources. |

### What you need for live monitoring

| Item | When you need it |
| --- | --- |
| Terraform directory and workspace | Identify the environment you want to scan. For an existing project, use the same directory and workspace that your team uses. |
| Remote state | Use an existing backend that the runner can reach, or follow the new lab setup below. |
| [Terraform 1.10 or later](https://github.com/hashicorp/terraform/releases/tag/v1.10.0), AWS CLI v2 with `aws login`, and PowerShell | Use these tools for the S3 lab example on Windows. |
| AWS administrator and lab operator | For a new lab, the administrator creates the bucket and grants access. The operator runs Terraform in the same account. |
| GitHub repository with Actions enabled | The planned workflow will run in the repository that contains your Terraform files. |
| Separate read-only AWS role | The live scan will use this role to read state and AWS resources. |
| Slack app and private channel | Optional. Use these if you want to receive live alerts. |

### Step 1. Configure remote Terraform state

If you already use a compatible remote backend, keep it. Record the project directory, workspace and state location for the scan. Skip the new lab instructions in steps 1 and 2. See [the remaining live workflow steps](#steps-3-to-9-live-workflow-setup-and-validation).

#### Set up private S3 state for a new lab

Use this example only for a new project with no existing state. The example uses Ireland (`eu-west-1`) and an IAM user named `driftctl-lab-admin`.

1. Open [Amazon S3 in Ireland](https://eu-west-1.console.aws.amazon.com/s3/home?region=eu-west-1).
2. Select **General purpose buckets** â†’ **Create bucket**.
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

#### Give the lab operator access

This policy allows Terraform to list names in one dedicated bucket and read or write one state file. It allows deletion only for the temporary lock file. Use this policy for the operator only. The planned GitHub scan uses a separate read-only role. See [Terraform S3 permissions](https://developer.hashicorp.com/terraform/language/backend/s3#permissions-required).

1. In [IAM](https://console.aws.amazon.com/iam/), select **Policies** â†’ **Create policy** â†’ **JSON**.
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
7. Open **IAM users** â†’ **driftctl-lab-admin** â†’ **Permissions**.
8. Select **Add permissions** â†’ **Add permissions** â†’ **Attach policies directly**.
9. Select `DriftCTL-Lab-Terraform-State`.
10. Select **Next** â†’ **Add permissions**.

Keep the existing sign-in and network permissions. This example needs no public access or additional bucket policy.

#### Connect PowerShell to the lab account

Use the operator's AWS CLI profile, `driftctl-lab`. If the session expired, run `aws login --profile driftctl-lab --region eu-west-1` and select the IAM user.

The first command creates a separate profile for tools that [use the AWS CLI for temporary credentials](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html). It saves the command that fetches credentials. Run it once. If you already use `driftctl-lab-tf` for another project, choose a new profile name in both lines.

```powershell
aws configure set credential_process 'aws configure export-credentials --profile driftctl-lab --format process' --profile driftctl-lab-tf
$env:AWS_PROFILE = 'driftctl-lab-tf'
$env:AWS_REGION = 'eu-west-1'
$env:AWS_DEFAULT_REGION = 'eu-west-1'
aws sts get-caller-identity --query Arn --output text
```

Make sure that the result contains your account ID and ends in `:user/driftctl-lab-admin`. If the result differs, stop. Do not continue as root.

#### Configure Terraform in a new directory

Use an empty directory outside the DriftCTL source code. If this path already exists, stop and inspect it before you proceed.

```powershell
$lab = Join-Path $HOME 'Documents\DevOps\driftctl-aws-lab\environments\development'
if (Test-Path -LiteralPath $lab) { throw 'Choose a new, empty directory.' }
New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null
Set-Location -LiteralPath $lab
```

Create `backend.tf` in that directory. Replace `YOUR_BUCKET_NAME` with the bucket name. Replace `YOUR_ACCOUNT_ID` with the 12-digit account ID from the PowerShell identity command. Keep the quotes.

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

The key is the path to the state file in S3. The policy covers only the `default` workspace. Keep credentials out of `backend.tf`. Exclude `.terraform/`, `*.tfstate*`, and saved plans from Git.

#### Test the connection

After the 15-minute wait, run these commands in the same PowerShell window. Replace `YOUR_BUCKET_NAME` first. Stop if a command fails.

```powershell
aws s3api list-objects-v2 --bucket YOUR_BUCKET_NAME --no-paginate --query KeyCount --output text
```

Expect `0` for the new bucket. If the bucket contains objects, stop and make sure that you selected the correct bucket.

```powershell
terraform init -input=false
terraform workspace show
terraform validate
terraform plan -input=false -lock-timeout=30s
```

Expect Terraform to connect to S3, show `default`, accept the configuration, and report no resource changes. If Terraform asks to migrate state, stop. This procedure covers a new lab only.

A successful plan tests the lock without creating AWS infrastructure. The state file can still be absent. After your first approved Terraform apply, look for `development/terraform.tfstate` in S3. Do not upload a blank file.

### Steps 3 to 9. Live workflow setup and validation

The remaining steps describe the planned workflow. The S3 setup ends here. Keep the sample workflow separate.

| Step | What the live workflow will need |
| --- | --- |
| 3. Configure GitHub authentication with AWS | GitHub will use OpenID Connect (OIDC) to request temporary credentials for the read-only role. |
| 4. Add the live monitoring workflow | The workflow will use your Terraform directory, workspace, backend and AWS Region. |
| 5. Configure Slack notifications | If you want alerts, the notification job will use a private channel and a webhook stored in GitHub. |
| 6. Run your first live scan manually | The first run will test access to the intended state and AWS account before you enable the schedule. |
| 7. Verify reports and notifications | Compare the report and audit log with the findings and any Slack message. |
| 8. Enable automatic scans every six hours | Enable the live schedule only after the manual scan succeeds and you review its results. |
| 9. Compare your results with live screenshots | We will add screenshots after we test the live workflow against AWS. |

<a name="troubleshooting"></a>

## 3. Troubleshooting

### Sample workflow errors

A clean scan returns exit code `0`. Drift returns `2`. The workflow accepts drift only when the report and audit log support the result. A scanner error returns `1`. Invalid arguments can also return `2` without a valid report.

| Symptom | What to do |
| --- | --- |
| No **Run workflow** button | Make sure that the file is under `.github/workflows/` on the default branch. Check [Actions access and write permissions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow). |
| GitHub cannot find `pyproject.toml` or `scripts/offline_monitor.py` | Use the [example for your repository](../examples/drift-monitor.yml). Keep both DriftCTL checkout settings intact. |
| `SCAN FAILED` | Open the scan step. Unless you chose `failure`, investigate the input or evidence error before using the results. |
| `WORKFLOW FAILED` | Find the first failed step outside the scan. If the tests failed, fix them before you repeat the scan. |

### AWS authentication errors

If the lab profile expires, run `aws login --profile driftctl-lab --region eu-west-1`. Select the lab IAM user. In the same PowerShell window, repeat the [profile setup](#connect-powershell-to-the-lab-account) from the `$env:AWS_PROFILE` line. If the identity ends in `:root`, stop and select the lab user before you run Terraform.

### Terraform state errors

| Symptom | What to do |
| --- | --- |
| S3 returns `AccessDenied` | Compare the bucket name and key in `backend.tf` with the operator's policy. Make sure that you use the correct profile. Keep public access blocked. |
| Terraform asks to migrate state | Stop. The new lab instructions assume an empty directory. Locate your existing state before you change backends. |
| No state file after the test plan | An empty lab can produce no state file. Look again after the first approved apply. Do not upload a blank file. |

### Slack notification errors

| Symptom | What to do |
| --- | --- |
| GitHub skipped `notify` | For manual runs, use the default branch and select the delivery box. For `clean`, select both boxes. For scheduled samples, set `DRIFTCTL_SAMPLE_SLACK` to `true`. |
| Missing or invalid webhook | Make sure that `slack-notifications` contains the environment secret `SLACK_WEBHOOK_URL` for your channel. |
| Slack delivery failed or remains uncertain | Look in the channel before you retry. The sender makes one attempt to avoid duplicates. You can still download a successful scan from GitHub. |

### Scheduling errors

The [optional sample schedule](#optional-schedule-the-sample-scan-every-six-hours) runs only the clean sample. If you see a clean report every six hours, the sample schedule works. It cannot show changes in your AWS account.

If no scheduled run appears, make sure that the default branch contains both schedule lines without the `#` symbols. Match the indentation in the example. GitHub can disable schedules after 60 days of inactivity in public repositories. Open **Actions** and enable the workflow again if needed.

### Report and audit log errors

| Symptom | What to do |
| --- | --- |
| No download link | Inspect the upload, download and comparison steps. If the first download fails, the workflow waits ten seconds and retries once by artifact ID. |
| The ZIP link no longer works | Sign in to GitHub with read access. If the artifact expired, start a new run. |

The intentional `failure` scenario produces no report or audit log. Open the failed run to see the error.
