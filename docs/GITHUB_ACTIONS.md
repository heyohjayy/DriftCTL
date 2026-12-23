# Run DriftCTL with GitHub Actions

Run DriftCTL on GitHub to see how it reports drift and sends Slack alerts. Start a scan from your browser. GitHub runs the scan on a temporary machine and saves the report and audit log in your repository.

## What goes in your repository?

You add one file to **your own GitHub repository**. The [DriftCTL example workflow](../examples/drift-monitor.yml) contains the instructions that GitHub Actions follows. You can use an existing repository or [create a repository](https://github.com/new) with a README.

Saving the file makes the workflow available in the Actions tab. When you start a run, GitHub creates a temporary machine. The `actions/checkout` step copies DriftCTL, its scripts, tests and sample files to that machine. The workflow installs DriftCTL, runs the tests and then scans the sample you chose.

Only the workflow file goes into your repository. You can download the report and audit log from the run summary.

## What does the scan compare?

DriftCTL compares [expected.json](../tests/fixtures/monitor/expected.json), a sample of applied Terraform state, with a file that represents AWS. For example, [clean.json](../tests/fixtures/monitor/clean.json) matches the expected state. [critical.json](../tests/fixtures/monitor/critical.json) simulates public SSH access. [mixed.json](../tests/fixtures/monitor/mixed.json) contains three differences.

Choose one scenario. You do not need to copy the JSON files or run every scenario. The [screenshots](#6-compare-your-results-with-the-screenshots) show the results of earlier runs.

> [!IMPORTANT]
> Both manual and scheduled runs use sample data. They do not read your Terraform files, state or AWS account.
> To inspect your own AWS resources from your computer, open [section 6 of the usage guide](USAGE.md#6-choose-your-first-scan). Expand **Option C: Scan your own Terraform-managed AWS environment**.

## What you need

| Item | When you need it |
| --- | --- |
| A GitHub repository with Actions enabled | Use a test repository or your team's Terraform repository. |
| Permission to add workflows and run them | You need write access to start a manual run. Follow your team's review rules. |
| Your default branch name | Look under Code on GitHub. This guide uses `main` as an example. |
| A Slack workspace, private channel and app | Optional. Use these to receive test messages. |
| Permission to manage GitHub environments | Optional. Ask a repository administrator to store the Slack secret in step 3. |
| A GitHub account with read access | Sign in to download reports from GitHub or a Slack link. |

You can follow the browser steps without installing anything on your computer. You need no AWS credentials or Terraform files.

## 1. Add the workflow to your repository

1. Open the [standalone workflow file](../examples/drift-monitor.yml) in the DriftCTL repository. Review the instructions before you copy them.
2. Select the copy icon beside **Raw** to copy the entire file.
3. Open **your own repository** on GitHub. Select **Code** → **Add file** → **Create new file**.
4. In **Name your file**, enter `.github/workflows/drift-monitor.yml`. GitHub uses the slashes to create any missing folders. If that file already exists, use `.github/workflows/driftctl-sample.yml` to keep your existing workflow.
5. Paste the entire file into the editor. Leave the schedule off and keep both DriftCTL source settings unchanged.

   <details>
   <summary>Which two lines keep the schedule off?</summary>

   Find these lines just above `permissions:`. The example already includes both `#` symbols.

   ```yaml
     # schedule:
     #   - cron: '17 */6 * * *'
   ```

   A `#` marks a comment, so GitHub ignores the rest of that line. If the symbols are missing, replace those two lines with the block above. Keep the spaces as shown. You can still start a scan manually. [Step 5](#5-run-the-sample-every-six-hours-optional) explains how to turn on the six-hour schedule later.

   </details>

   <details>
   <summary>Which repository and ref lines do I keep?</summary>

   Search the file for `actions/checkout@v4`. These two lines appear under `with:` in both the `monitor` and `notify` jobs.

   ```yaml
             repository: heyohjayy/DriftCTL
             ref: 1b9fad7f22230c56d13d807beb72e3e319dbf977
   ```

   Keep both copies exactly as shown. The `repository` value tells GitHub where to fetch DriftCTL. Your own repository holds the workflow file.

   The `ref` value is a commit ID, a unique identifier for a saved version of the code. It keeps the scan and Slack notification code on the same version, even when DriftCTL changes. You do not need to open the commit or copy its files.

   </details>

6. Select **Commit changes**. If your team uses pull requests, merge the change into your default branch before continuing.

## 2. Run your first scan

1. In your repository, open **Actions** → **DriftCTL sample scan**.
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

## 3. Connect Slack (optional)

If you only want a manual report, you can stop here. For scheduled reports without Slack, skip to [step 5](#5-run-the-sample-every-six-hours-optional). For Slack, complete these three steps once.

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
2. Select **Create New App** → **Pick features** → **Continue**. If Slack shows **From scratch**, select that option.
3. Name the app `DriftCTL`. Select the workspace that contains your channel, then select **Create App**.
4. In the app settings, open **Incoming Webhooks**. Turn on **Activate Incoming Webhooks**.
5. Select **Add New Webhook to Workspace**. Choose your private channel and authorize the app.
6. Under **Webhook URLs for Your Workspace**, copy the URL for that channel. Paste it only into the secret in step 3c.

If you already have an app, open it and start at item 4. If Slack requires approval, ask your workspace administrator to approve the app. See [Slack's webhook guide](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/).

</details>

<details>
<summary>3c. Store the webhook in your GitHub repository</summary>

1. Open your repository on GitHub. Select **Settings** → **Environments** → **New environment**.
2. Enter `slack-notifications` and select **Configure environment**. If the environment already exists, open it.
3. Under **Deployment branches and tags**, choose **Selected branches and tags**.
4. Select **Add deployment branch or tag rule**. Choose **Branch** and enter your exact default branch name, for example `main`.
5. Save the rule. Keep access limited to that branch.
6. Under **Environment secrets**, select **Add environment secret**.
7. Enter `SLACK_WEBHOOK_URL` as the name. Paste the webhook URL into the value field and select **Add secret**.
8. Make sure that GitHub lists the secret name under `slack-notifications`.

Only the delivery job uses this secret. If **Environments** is missing, ask an administrator to check your [GitHub plan and permissions](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments). You can still use the GitHub preview without Slack.

</details>

## 4. Send a test message

1. Return to **Actions** and open the workflow from step 2.
2. Select **Run workflow** on your default branch. Choose `mixed`.
3. Select **Send this test notification to Slack**. Leave **Include a confirmation when the scan is clean** clear.
4. Start the run. Make sure that both `monitor` and `notify` pass.
5. Open your Slack channel. Look for one message with `Test` and `CRITICAL DRIFT DETECTED` in the heading.
6. Select **Download report and audit log**. Compare the three findings with `mixed/report.md`.

For a green confirmation, choose `clean` and select both boxes. For drift alerts, only the first box is necessary. Each manual run sends at most one message.

## 5. Run the sample every six hours (optional)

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

Save the change to the default branch through your normal review process.

After the next scheduled time, open **Actions** → **DriftCTL sample scan**. Look for a run with the event **Schedule**.
Open the run and download the ZIP as in step 2.

GitHub requests runs at 00:17, 06:17, 12:17 and 18:17 UTC. [Scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) use the default branch and can start late.

<details>
<summary>Send scheduled sample results to Slack or turn them off</summary>

Manual checkboxes apply to one run. Scheduled runs save reports in GitHub and skip Slack by default.

1. Complete step 3 and test delivery in step 4.
2. In your repository, open **Settings** → **Secrets and variables** → **Actions** → **Variables**.
3. Select **New repository variable**. Name it `DRIFTCTL_SAMPLE_SLACK` and enter `true` as the value.
4. Select **Add variable**. Expect a test confirmation or a failure alert on the next scheduled run.

Store only `true` or `false` in this variable. Keep the secret URL in the environment from step 3c.

To silence scheduled messages, set the variable to `false`. To stop scheduled runs, comment out both schedule lines again. Manual runs remain available.

</details>

## 6. Compare your results with the screenshots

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

### Check multiple findings in one message

Run `mixed`. DriftCTL uses the highest severity for the heading and lists all three findings in one message.

1. `DRIFT-0002` shows critical drift on `public-ssh`.
2. `DRIFT-0001` shows moderate drift on `extra-group`.
3. `DRIFT-0003` shows minor drift on `monitor`.

![One Slack message lists critical, moderate and minor drift in order of severity.](screenshots/35-sprint4a2-slack-mixed-severity-drift.png)

Select **Download report and audit log**. Match the three IDs in Slack to the entries in `mixed/report.md`.
The IDs stay the same when DriftCTL sorts the findings.

### Read the report and audit log

1. Run `critical` and download the ZIP from the summary or the Slack alert.
2. Extract the ZIP. Open `critical/report.md` and find `DRIFT-0001`.
3. Compare the expected and current rules. The sample allows SSH from any IPv4 address on port 22.
4. Read the recommended action and the approval requirement. DriftCTL leaves the decision to you.
5. Open `critical/events.jsonl`. Match the first `scan_id` to the report. Each line records one event.

![The critical report shows port 22 open to any IPv4 address and lists the steps for review.](screenshots/34-sprint4a2-critical-drift-report.png)

GitHub stores the ZIP as a downloadable file called an artifact. The workflow requests seven days of storage. It compares the downloaded files with the originals before it adds the link to the summary.

### Recognize an intentional failure

Run `failure` last with Slack delivery enabled. This sample contains invalid data. Expect a red `monitor` job and a green `notify` job. Select **View workflow run** to inspect the error. This test produces no report or audit log.

![Slack reports the intentional scan failure and links to the workflow run.](screenshots/36-sprint4a2-slack-scan-failure.png)

## Troubleshooting

A clean scan returns exit code `0`. Drift returns `2`. The workflow accepts drift only when the report and audit log support the result. A scanner error returns `1`. Invalid arguments can also return `2` without a valid report.

| Symptom | What to do |
| --- | --- |
| No **Run workflow** button | Make sure that the file is under `.github/workflows/` on the default branch. Check [Actions access and write permissions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow). |
| GitHub cannot find `pyproject.toml` or `scripts/offline_monitor.py` | Use the [example for your repository](../examples/drift-monitor.yml). Keep both DriftCTL checkout settings intact. |
| No scheduled run | Check the indentation in step 5. Inactive public repositories can have schedules disabled after 60 days. Open **Actions** and enable the workflow again if needed. |
| `SCAN FAILED` | Open the scan step. Unless you chose `failure`, investigate the input or evidence error before using the results. |
| `WORKFLOW FAILED` | Find the first failed step outside the scan. If the tests failed, fix them before you repeat the scan. |
| No download link | Inspect the upload, download and comparison steps. If the first download fails, the workflow waits ten seconds and retries once by artifact ID. |
| The ZIP link no longer works | Sign in to GitHub with read access. If the artifact expired, start a new run. |
| GitHub skipped `notify` | For manual runs, use the default branch and select the delivery box. For `clean`, select both boxes. For scheduled runs, see step 5. |
| Missing or invalid webhook | Make sure that `slack-notifications` contains the environment secret `SLACK_WEBHOOK_URL` for your channel. |
| Slack delivery failed or remains uncertain | Look in the channel before you retry. The sender makes one attempt to avoid duplicates. You can still download a successful scan from GitHub. |


<details>
<summary>For DriftCTL contributors only</summary>

In the DriftCTL repository, use [Drift monitor (offline)](../.github/workflows/drift-monitor.yml). It reads the files from this repository. On a pull request that changes monitor files, open **Checks** and select **monitor**. The summary shows six sample scans. Pull requests never send Slack messages. Step 5 applies only to the separate example.

</details>
