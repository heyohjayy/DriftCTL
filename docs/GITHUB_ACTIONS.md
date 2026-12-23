# Validate GitHub Actions and Slack with sample data

This guide covers the DriftCTL test environment. The [workflow](../.github/workflows/drift-monitor.yml) uses [sample inventories](../tests/fixtures/monitor/).
It runs the tests first. Pull requests run six scans. A manual run tests one scenario.
You need a GitHub account with read access to download the files.

> [!NOTE]
> Pull requests only preview messages in GitHub. A manual run can send one real Slack message with test data.
> These tests use no AWS credentials, live Terraform state, or schedule.
> For a live scan from your own computer, use the [usage guide](USAGE.md).

## Review a pull request

1. Open the pull request on GitHub.
2. Select Checks.
3. Select the monitor job under Drift monitor (offline).
4. Open the run summary. Find the six headings that start with `Offline scan`.

The workflow runs when a pull request changes the workflow, monitor script, monitor tests, or sample inventories.
If you only change documentation, use the most recent run for the same code.

<details>
<summary>Configure the test channel and GitHub environment once</summary>

1. Create a private Slack channel such as `#drift-alerts`.
2. Open [Slack apps](https://api.slack.com/apps) and select the DriftCTL app in that workspace.
3. Open Incoming Webhooks and enable Activate Incoming Webhooks.
4. Select Add New Webhook to Workspace and authorize the test channel.
5. Open the repository on GitHub. Under Settings, select Environments.
6. Create or open `slack-notifications`.
7. Under Deployment branches and tags, choose Selected branches and tags.
8. Allow `main` and, during branch testing, `feat/sprint4-slack-integration` as separate branch rules.
9. Under Environment secrets, add `SLACK_WEBHOOK_URL`. Paste the channel webhook URL into the value field.
10. After the merge, remove the temporary branch rule.

Keep the URL out of screenshots, logs, and source control. Anyone with the URL can post to the channel.
See [Slack incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/) and [GitHub environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

</details>

## Test one scenario manually

You need write access to the repository. Start with a preview.

1. Open Actions and select Drift monitor (offline).
2. Select Run workflow and choose the branch with the Slack changes.
3. Choose `clean` and leave both boxes clear.
4. Select Run workflow. Open the summary and look for `Clean (exit 0)` and `No alert`.
5. Confirm the Slack destination. Repeat with Send this test notification to Slack selected.
6. Leave the clean confirmation off for this run. Make sure that GitHub skips the `notify` job.
7. Repeat with both boxes selected. Open the Slack channel and look for one green confirmation.

![Slack confirms one expected resource, one live resource and zero findings.](screenshots/31-sprint4a2-slack-clean-confirmation.png)

For each remaining scenario, start a new run. Select Send this test notification to Slack and clear the clean confirmation box.
The clean setting only affects scans with zero findings.

If the form lacks the new inputs, use the [GitHub CLI](https://cli.github.com/manual/gh_workflow_run) after the branch reaches GitHub.
This example runs a preview on the test branch. It keeps Slack delivery off.

```shell
gh workflow run drift-monitor.yml --repo heyohjayy/DriftCTL --ref feat/sprint4-slack-integration -f scenario=mixed -f send_slack=false -f notify_clean=false
```

The delivery job accepts manual runs from the two allowed branches only. It skips a clean scan unless you select both boxes.
Each Slack message starts with `Test`. A successful scan includes links to the evidence ZIP and the workflow run.
The failure test sends only the run link. It deliberately fails the scan job even when Slack accepts the message.

## Compare the Slack alerts

| Scenario | What changed | Expected preview |
| --- | --- | --- |
| `clean` | Nothing changed | No alert by default |
| `minor` (folder `ordinary`) | The Owner tag changed from platform to operations | Minor, informational |
| `moderate` | A new rule allows TCP port 443 from `10.0.0.0/8` | Moderate, review required |
| `severe` | The expected security group is missing | Severe, urgent review |
| `critical` | A new rule allows SSH on port 22 from any IPv4 address | Critical, immediate attention required |
| `mixed` | Public SSH, an extra group, and a changed tag | One critical preview with all three findings |
| `failure` (manual only) | Invalid inventory file | Scan failed, investigation required |

Each drift alert shows the resource, change, expected and current values, and recommended action.
The engineer decides what to change. DriftCTL never applies the recommendation.

<details>
<summary>Compare the minor and moderate alerts</summary>

Run `minor`, then `moderate`. Look for the change to the Owner tag in the first message.
The second message shows the new rule for TCP port 443.

![Slack shows a minor ownership change and a moderate inbound rule change.](screenshots/32-sprint4a2-slack-minor-moderate-drift.png)

</details>

<details>
<summary>Compare the severe and critical alerts</summary>

Run `severe`, then `critical`. The first message identifies the missing security group.
The second message shows SSH access from any IPv4 address. Use its download link in the next section.

![Slack shows a missing security group and public SSH access in two separate scans.](screenshots/33-sprint4a2-slack-severe-critical-drift.png)

</details>

### Check multiple findings in one message

Run `mixed`. Slack uses the highest severity for the heading and lists all three findings in one message.

1. `DRIFT-0002` shows critical drift on `public-ssh`.
2. `DRIFT-0001` shows moderate drift on `extra-group`.
3. `DRIFT-0003` shows minor drift on `monitor`.

![One Slack message lists critical, moderate and minor drift in order of severity.](screenshots/35-sprint4a2-slack-mixed-severity-drift.png)

Select Download report and audit log. Match the three IDs in Slack to the entries in `mixed/report.md`.
The IDs stay the same when DriftCTL sorts the findings.

## Download the evidence

An artifact is a ZIP file that GitHub stores for the run.
The workflow downloads the artifact and compares every file with the original before it adds the download link.

1. In the critical Slack alert, select Download report and audit log. You can also download the ZIP from the run summary.
2. Extract the ZIP file.
3. Open the folder for your scenario.
4. Open `critical/report.md`. Find `DRIFT-0001` and compare the inbound rule with the Slack message.
5. Compare the report scan ID with `scan_id` on the first line of `events.jsonl`.
6. Read the remediation plan. Select View workflow run in Slack to return to the same run.

![The critical report shows port 22 open to any IPv4 address and lists the steps for review.](screenshots/34-sprint4a2-critical-drift-report.png)

For a clean scan, look for `No drift detected.` in `clean/report.md`.
For a pull request, compare the scan IDs in all six folders.

Each folder contains a Markdown report and a JSONL audit log.
Each line of the log records one event. The monitor checks the links between events for each scan.
GitHub keeps the artifact for seven days.

## Investigate a failed run

A clean scan returns exit code `0`. A scan with drift returns `2` when the evidence confirms the findings.
Both outcomes can pass the workflow. A scan error returns `1`. Invalid arguments can also return `2` without valid evidence.

Run `failure` last with Slack delivery enabled. This test supplies invalid data on purpose.
Expect a red `monitor` job, a green `notify` job and a `SCAN FAILED` alert with only the run link.

![Slack reports the intentional scan failure and links to the workflow run.](screenshots/36-sprint4a2-slack-scan-failure.png)

Select View workflow run to inspect the scanner error. The invalid inventory prevents DriftCTL from producing a report or audit log.

A `WORKFLOW FAILED` alert means a step outside the scan failed. Open the run and locate the first failed step.
If the initial download fails, the workflow waits ten seconds and retries once by artifact ID.
It compares the downloaded files with the originals before it sends the findings.

| Symptom | Next step |
| --- | --- |
| No scan summary | Open the first failed step. If the tests failed, fix them before you repeat the scan. |
| Scan failed or the evidence does not match | Open the scan step and read the error for that sample. Treat the result as unknown. |
| No download link | Inspect the upload, download, and comparison steps. The link appears only after all three succeed. |
| GitHub cannot find the artifact after upload | Check the retry step and the Artifacts section of the run. If the retry fails, open the upload log and compare the artifact ID. |
| The link expired | Start a new run to create fresh evidence. |
| Slack job skipped | Check the event, branch, delivery option, and clean confirmation setting. Pull requests never send messages. |
| Missing or invalid webhook | Check the environment name and secret. Use the incoming webhook for the test channel. |
| Slack delivery unconfirmed | Check the channel before you retry. The sender makes one attempt to avoid duplicate messages. |
| Slack job failed after a successful scan | Open the run summary to download the evidence. A delivery error does not change the scan result. |
