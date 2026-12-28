# DriftCTL architecture

DriftCTL compares the last recorded Terraform state with AWS. It can also compare two local JSON files. It writes findings and recommendations for human review. It never changes AWS or updates Terraform state.

## Remote state and live monitoring

The [live AWS lab workflow](../.github/workflows/aws-lab-scan.yml) compares the VPC and security group recorded in S3 with their current AWS settings. The [standalone sample workflow](../examples/drift-monitor.yml) uses sample files. Its separate schedule stays off by default.

The live scan runs manually on `main`. The optional [six-hour schedule](GITHUB_ACTIONS.md#step-8-monitor-the-aws-lab-every-six-hours) is off. The workflow, GitHub environment and AWS role must all allow the same repository branch. Pushes and pull requests never start the live scan.

Manual and scheduled scans share the `driftctl-aws-lab` [concurrency group](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency). A new run leaves the active scan in progress. A newer pending run can replace an older pending run.

```mermaid
flowchart TD
    T["Lab operator runs Terraform"] -->|Creates the network| AWS["AWS in Ireland"]
    T -->|Saves state| S["Private S3 bucket"]
    M["Manual run on main"] --> G["Scan in aws-drift-lab"]
    H["Optional six-hour schedule on main (off by default)"] --> G
    G -->|OpenID Connect| R["AWS read-only role"]
    R -->|Temporary credentials| J["GitHub runner"]
    J -->|GetObject for one key| S
    S -->|Temporary local copy| TF["terraform show -json"]
    TF -->|Recorded resource values| D["DriftCTL"]
    TF -->|VPC and security group IDs| C["Lab inventory script"]
    C -->|Two EC2 read requests| AWS
    AWS -->|Current resource values| D
    D -->|Verified counts| A["Run summary"]
    D -->|Clean scan only| E["Downloadable report and audit log"]
    G -->|Job result and verified counts if available| N["Slack job in slack-notifications"]
    N -->|Summary and GitHub links| L["Slack channel"]
```

The operator runs Terraform with an S3 backend that stores and locks state. The GitHub job runs `terraform init -backend=false -input=false -lockfile=readonly` in [aws-lab-scan](../infra/terraform/aws-lab-scan/). This installs the locked AWS provider so Terraform can interpret the resource fields. The job never initializes the S3 backend or runs a plan or apply.

The job requests only `development/terraform.tfstate` with the expected bucket owner. Terraform converts the downloaded copy to JSON. The script requires the [two specific lab resources](GITHUB_ACTIONS.md#step-4-run-the-live-aws-lab-scan) in the root module. It stops if the state has extra resources or child modules.

The [lab script](../scripts/aws_lab_scan.py) looks up the VPC and security group by their recorded IDs. An empty response can indicate a missing resource. A failed request stops the job. The IAM role allows regional VPC and security group reads, but the script queries only those two IDs.

The script passes the converted state to `--expected` and the fresh EC2 responses to `--live`. The detector still [matches snapshots by key](#provider-neutral-data-model). The scan cannot discover extra resources. The [local scanner](USAGE.md#6-choose-your-first-scan) can collect a wider inventory.

Raw state, inventory and detailed findings stay on the temporary runner. The script checks the report, audit events, scan ID, counts and exit code. It rejects collection diagnostics. Only a clean comparison with two resources on each side can produce a download. The script compares both clean files with the expected output before upload.

The [Slack job](GITHUB_ACTIONS.md#step-7-send-a-live-aws-result-to-slack) runs separately from the AWS job. Only the delivery step receives the webhook. Manual runs send alerts on request. For a clean confirmation on a manual run, select both Slack options.

When the schedule is on, only the first attempt of each run can send a Slack message. A clean result includes counts and a link to the evidence. The workflow requests seven days of storage. Drift alerts include counts without resource details. Failure alerts omit partial counts. Each message links to the run.

The [workflow in version 1.2.0](https://github.com/heyohjayy/DriftCTL/blob/v1.2.0/.github/workflows/aws-lab-scan.yml) sent clean confirmations only on request for manual scans. [Version 1.2.1](https://github.com/heyohjayy/DriftCTL/releases/tag/v1.2.1) also sends a clean confirmation when the schedule is on.

Canceled runs, skipped scans and repeat attempts skip delivery. If GitHub never starts a run, the workflow cannot send a message. See [scheduling errors](GITHUB_ACTIONS.md#scheduling-errors).

## Design goals

- Keep infrastructure changes separate from scans. Only the operator runs Terraform to create, change or remove resources.
- Convert each input to a common resource model before comparison.
- Explain the evidence behind each finding and leave the decision to the operator.
- Write a report and a linked audit history for each completed scan.

## Scan pipeline

The local command accepts one expected source and one live source. An offline scan uses both files. A local AWS scan uses Terraform and the AWS collector.

```mermaid
flowchart TD
    T["Selected Terraform workspace"] -->|terraform show -json| A["Terraform adapter"]
    F["Expected JSON file (--expected)"] --> A
    W["AWS inventory"] -->|Read APIs| B["AWS adapter"]
    L["Live JSON file (--live)"] --> B
    A --> E["Filter expected snapshots by tag"]
    B --> R["Filter live snapshots by tag"]
    E --> D["Match keys and compare attributes"]
    R --> D
    D --> P["Classify findings and recommend actions"]
    P --> M["Prepare temporary Markdown report"]
    M --> J["Verify and append audit log"]
    J --> S["Replace the previous report"]
    S --> O["Display summary and return exit code"]
```

The [CLI](../src/driftctl/cli.py) reads `driftctl.toml` in the current directory unless the operator selects a file with `--config`. Paths in that file resolve from its directory. Command-line paths resolve from the working directory. Explicit options override file defaults. Supplying both input files bypasses the defaults after configuration validation.

The local Terraform loader runs only `terraform show -json` in the chosen project. It uses the workspace and credentials available to Terraform. Editing a `.tf` file alone does not change the comparison. The AWS collector uses the selected profile, Region and optional assumed role.

## Components

| Layer | Responsibility | Main modules |
| --- | --- | --- |
| CLI and configuration | Resolves `driftctl.toml` and command-line options, validates inputs, coordinates a scan, renders terminal output, and returns automation-friendly exit codes. | `cli.py`, `scan_config.py` |
| Expected-state loader | The CLI reads `--expected` directly. For `--terraform-dir`, the loader asks Terraform for the recorded state. | `cli.py`, `loaders/terraform_cli.py` |
| Live inventory | The CLI reads `--live` directly. Otherwise, the collector queries supported AWS services and records known limitations. | `cli.py`, `collectors/aws.py` |
| Adapters | Convert raw Terraform state and boto3 responses into the provider-neutral snapshot model. | `adapters/terraform_state.py`, `adapters/boto3_snapshots.py`, service helpers |
| Scope filter | Applies optional `KEY=VALUE` tag scope consistently to expected and live snapshots. | `scoping.py` |
| Drift detector | Matches snapshots by key and records missing, unmanaged or modified resources. | `detector.py` |
| Policy and presentation | Assigns severity, assesses known impacts, explains the difference, and produces a conservative recommended next action. | `iam.py`, `severity_rules.py`, `presentation.py` |
| Evidence writers | Prepare a private summary, append audit events, publish the report and display the result. | `evidence.py`, `reporting.py`, `audit.py`, `scan_files.py` |

## Provider-neutral data model

A `ResourceSnapshot` describes one resource and the attributes DriftCTL can compare. It contains an identity, a category and the normalized attributes. It can also hold a Terraform address and a `provider_managed` flag.

The [detector](../src/driftctl/detector.py) compares resources from the same provider and resource type. The [Terraform adapter](../src/driftctl/adapters/terraform_state.py) and [AWS adapter](../src/driftctl/adapters/boto3_snapshots.py) supply the resource ID and display name when available.

| Resource | How DriftCTL matches it | What the report shows |
| --- | --- | --- |
| VPC or EC2 instance | Resource ID | A change to the `Name` tag alone produces one modified resource. |
| Security group | Group ID | Two groups called `web` in different VPCs keep their own findings. |
| S3 bucket | Bucket name | The bucket includes its public access and encryption settings. |
| Route 53 record | Hosted zone ID, record name, type and routing set identifier when present | Two weighted records can share a name and still match separately. |

Different IDs identify different resources, even when the names match. If an inventory lacks an ID, DriftCTL can match a unique name. A repeated ID or an ambiguous name without an ID stops the scan with exit code `1`. Review the conflicting entries before you run the scan again.

The adapters can combine several Terraform resources into one snapshot. For example, supported standalone security group rules join their parent group. A state list and a scan summary can therefore show different counts.

The filter requires every requested tag on each side independently. Terraform's `tags_all` includes defaults from the provider. If an EKS node group has no tags, the filter uses its cluster tags. DriftCTL still compares the tags on the node group itself. A changed tag can exclude one side. A filter that excludes both sides can produce a clean scan with zero resources.

| Drift type | Meaning within the selected scope |
| --- | --- |
| `missing` | Only the Terraform inventory contains the key. Review workspace, Region and filters before inferring deletion. |
| `unmanaged` | Only the AWS inventory contains the key. Another workspace can manage it. The detector skips live-only snapshots marked `provider_managed`, such as zone apex NS and SOA records. |
| `modified` | Both inventories contain the key and at least one supported attribute differs. |

For matching keys, the detector compares top-level attributes. A missing field and an explicit null value compare as equal at the top level. The detector ignores dictionary key order and the order of collections such as security group rules. It preserves the order of ECS command arguments, placement strategies, Lambda layers and load balancer actions.

For network access control lists, DriftCTL compares TCP and UDP port ranges and ICMP types and codes. It ignores those fields for rules that cover all protocols.

## Classification and recommendations

The [severity rules](../src/driftctl/severity_rules.py) run in order. The first matching rule assigns `minor`, `moderate`, `severe` or `critical` and recommends an action. The engine evaluates findings only. A clean result cannot establish that the configuration is secure.

DriftCTL classifies a missing resource before it evaluates live access. The report flags public access or an AdministratorAccess policy in Terraform separately before you restore a group or role. A tag change alone does not count as new public access.

DriftCTL checks IAM statements for broad grants. A service wildcard such as `s3:*` alone does not trigger an administrator warning. If a wildcard grant includes a condition, DriftCTL asks for review. It cannot determine which requests satisfy the condition.

The critical security group rule looks for new public IPv4 ingress on port 22, port 3389, all ports or all protocols. It does not test the IPv6 range `::/0`. The [coverage table](../README.md#what-a-scan-covers) lists other limits.

The report shows the available expected and live values. For new or missing resources, one side reads `Not applicable`. The presentation layer assesses security, cost and availability separately. It uses `NOT ASSESSED` where the impact is unknown.

The team decides whether the observed change was intentional. DriftCTL never applies a recommendation.

## Reports and audit evidence

DriftCTL compares Lambda environment variables, ECS container settings and EventBridge targets in memory. The terminal, Markdown report and audit log show affected names and the type of change. They omit the underlying values, even when a different setting changed. Keep these files private because other fields can reveal account details and security settings.

DriftCTL rejects output paths that overlap the scan inputs or each other. It prepares the report in a temporary file and replaces the previous report after the audit write succeeds. Match the report's scan ID to the latest `scan` event in that log. Review the counts and any collection diagnostics before accepting a clean result.

The [audit writer](../src/driftctl/audit.py) records one JSON object per line (JSONL). It writes a scan event, one event per diagnostic and three events per finding. Those three events record the finding, severity decision and recommendation.

The writer locks the audit file while it verifies the existing events and appends new ones. If the last event lacks a line break, the writer adds one. Use separate report paths for concurrent scans.

Each new event includes the previous event's hash and its own SHA-256 hash. When it encounters older unlinked JSON events, it records their count and a hash of their contents in an anchor event.

> [!IMPORTANT]
> If the audit write fails, the previous report stays in place. If the final report replacement fails, the log can contain a newer scan. Match the scan IDs before you use either file.
>
> Keep an independent, access-controlled copy if you need to detect loss of the file or its final entries. The local chain alone cannot establish that the retained history is complete.

## Read-only safety boundary

DriftCTL reads AWS configuration and Terraform state. It writes only local evidence and configuration. The separate GitHub preparation step initializes a provider without a backend. Only the lab operator provisions resources or performs cleanup.

The [inventory policy](../infra/iam/driftctl-read-only-policy.json) permits the collector to read multiple services. It does not grant S3 state object access or `sts:AssumeRole`. For `--role-arn`, arrange permission to assume the target role and configure its trust policy separately. Terraform needs its own backend access.

Tags limit comparisons. Some APIs list resources before filtering. The Region selects regional clients, while IAM and Route 53 can return account-wide data. Use AWS permissions to limit what the identity can read.

## Automation boundary

Use the [scan exit code](USAGE.md#7-read-the-results) with the terminal output and evidence from the same run.

| Exit code | Meaning |
| --- | --- |
| `0` | The scan completed with no findings, or none reached the explicit `--fail-on` threshold. |
| `1` | The scan failed. Common causes include configuration, state access, collection and audit errors. |
| `2` | A completed scan found drift at or above the selected threshold. By default, any finding qualifies. Invalid CLI arguments can also return `2` before a scan starts. |

The threshold affects the exit code only. Reports and audit events still include every finding.

If the CLI reports an argument error, the scan never started. Before you interpret code `2` as drift, look for a new report and matching audit events.

The live workflow treats verified drift as a successful comparison. Read the scan summary to distinguish drift from a clean result. The sample workflows also compare the findings with the selected scenario.

### Offline scans and Slack delivery

The [offline monitor](../scripts/offline_monitor.py) runs one scan per sample inventory.
It validates the audit chain, scan ID, event counts, report, and exit code before it builds a preview.
It compares the results with the expected severity levels for that sample.
If a scan or evidence check fails, the monitor writes a failure preview and fails the job.

The monitor reads each finding from the audit log and keeps its original report ID.
It sorts findings by severity and uses the highest severity in the heading.
For a manual clean scan, select the confirmation option to generate a preview.

The [project workflow](../.github/workflows/drift-monitor.yml) stores the evidence in GitHub and compares the download with the original files.
If the first download fails, the workflow waits ten seconds and retries once with the ID from the upload.
The retry uses a separate folder so that partial files cannot affect the comparison.

Pull requests that match the workflow paths run six samples without access to the Slack environment.
Manual runs select one sample. Only manual runs on `main` can send Slack messages, and the operator must enable delivery.

The [example workflow](../examples/drift-monitor.yml) lets other repositories run the same samples on demand.
Its [optional six-hour schedule](GITHUB_ACTIONS.md#optional-schedule-the-sample-scan-every-six-hours) runs the clean sample.
Slack delivery requires the default branch. For scheduled messages, set the repository variable `DRIFTCTL_SAMPLE_SLACK` to `true`.

Both workflows use a separate [Slack sender](../scripts/slack_notify.py).
The `slack-notifications` environment supplies the webhook to the delivery step. The test and scan steps never receive it.
The sender uses the validated preview and the artifact ID to build one message. Each finding has its own section.
On failure, it links only to the run and preserves the failed job status.
The sender makes one HTTPS request to Slack. It follows no redirects and never prints response bodies.
These tests use no AWS access.

## Extending AWS coverage

Use these steps when adding a resource type.

1. Add Terraform-state adaptation to produce the expected snapshot.
2. Add only the AWS read collection required for the live snapshot.
3. Define matching keys and comparable attributes for both sources. Test duplicate names and tag changes.
4. Add or extend severity, impact, explanation, and remediation rules.
5. Add focused unit tests and update the least-privilege IAM policy test.
6. Validate the path in a non-production environment and record sanitized evidence.

The scanner requires Terraform JSON with `values.root_module`. It rejects unknown AWS inventory keys and incomplete ECS lookups. If an S3 encryption or public access setting lacks its parent bucket in state, the scan stops and identifies the affected resource. An empty root module and an empty AWS inventory are valid.

The Terraform adapter reports unsupported managed resource types in collection diagnostics. It skips data sources. Review the diagnostics to see what the comparison covered.

## Related documentation

- The [usage guide](USAGE.md) explains local scans and results.
- The [Linux walkthrough](LINUX_USAGE.md) creates and removes a small test environment.
- The [GitHub Actions guide](GITHUB_ACTIONS.md) covers sample and live workflows.
- The [validation guide](VALIDATION.md) shows the controlled tests and their results.
- The [read-only IAM policy](../infra/iam/driftctl-read-only-policy.json) lists permissions for local AWS scans.
- The [evidence index](screenshots/README.md) links each set of screenshots to its test instructions.
