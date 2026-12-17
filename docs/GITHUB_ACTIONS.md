# Run DriftCTL with GitHub Actions

The [offline workflow](../.github/workflows/drift-monitor.yml) compares six [sample inventories](../tests/fixtures/monitor/) with the same expected security group.
It runs the tests first, then runs `driftctl scan` for each sample.
You need a GitHub account with read access to download the files.

> [!NOTE]
> The workflow shows Slack previews in GitHub. It sends no messages.
> It uses no AWS credentials, Terraform state, Slack webhook, or schedule.
> For a live scan from your own computer, use the [usage guide](USAGE.md).

## Open a run

1. Open the pull request on GitHub.
2. Select Checks.
3. Select the monitor job under Drift monitor (offline).
4. Open the run summary. Find the six headings that start with `Offline scan`.

The workflow runs when a pull request changes the workflow, monitor script, monitor tests, or sample inventories.
If you only change documentation, use the most recent run for the same code.

<details>
<summary>Run the test manually after the workflow reaches the default branch</summary>

You need write access to start a manual run.

1. Open Actions in the repository.
2. Select Drift monitor (offline).
3. Select Run workflow.
4. Choose the branch to test.
5. To see a clean message, select Preview a confirmation for clean scans.
6. Select Run workflow to start the test.
7. Open the new run and read the summary.

The option affects only the clean preview. Both settings save the clean report and audit log.

</details>

## Read the notification previews

| Sample folder | What changed | Expected preview |
| --- | --- | --- |
| `clean` | Nothing changed | No alert by default |
| `ordinary` | The Owner tag changed from platform to operations | Minor, informational |
| `moderate` | A new rule allows TCP port 443 from `10.0.0.0/8` | Moderate, review required |
| `severe` | The expected security group is missing | Severe, urgent review |
| `critical` | A new rule allows SSH on port 22 from any IPv4 address | Critical, immediate attention required |
| `mixed` | Public SSH, an extra group, and a changed tag | One critical preview with all three findings |

Each preview shows the resource, change, expected and current values, and recommended action.
The engineer decides what to change. DriftCTL never applies the recommendation.

For the mixed scan, look for these entries in order.

1. `DRIFT-0002` shows critical drift on `public-ssh`.
2. `DRIFT-0001` shows moderate drift on `extra-group`.
3. `DRIFT-0003` shows minor drift on `monitor`.

The preview keeps the report IDs so that you can find each entry in the report.

## Download the evidence

An artifact is a ZIP file that GitHub stores for the run.
The workflow downloads the artifact and compares every file with the original before it adds the download link.

1. In the run summary, select Download verified reports and audit logs.
2. Extract the ZIP file.
3. Open the `clean` folder.
4. Make sure that `report.md` says `No drift detected.`.
5. Compare the report scan ID with `scan_id` on the first line of `events.jsonl`.
6. Repeat the ID comparison in the other five folders.

Each folder contains a Markdown report and a JSONL audit log.
Each line of the log records one event. The monitor checks the links between events for each scan.
GitHub keeps the artifact for seven days.

## Investigate a failed run

A clean scan returns exit code `0`. A scan with drift returns `2` when the evidence confirms the findings.
Both outcomes can pass the workflow. A scan error returns `1`. Invalid arguments can also return `2` without valid evidence.

If the scan or evidence check fails, the summary shows a failure preview and the job stops.
The automated tests simulate this failure separately from the six successful scans.

| Symptom | Next step |
| --- | --- |
| No scan summary | Open the first failed step. If the tests failed, fix them before you repeat the scan. |
| Scan failed or the evidence does not match | Open the scan step and read the error for that sample. Treat the result as unknown. |
| No download link | Inspect the upload, download, and comparison steps. The link appears only after all three succeed. |
| The link expired | Start a new run to create fresh evidence. |
