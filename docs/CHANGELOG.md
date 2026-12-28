# Changelog

## [1.2.1](https://github.com/heyohjayy/DriftCTL/releases/tag/v1.2.1) - 2026-12-28

DriftCTL 1.2.1 fixes missed drift, reduces false alerts and protects local scan files.

### Fixed

- DriftCTL uses resource IDs to distinguish resources with the same name. It stops if it cannot match them safely.
- Network access control lists now include TCP and UDP port ranges and ICMP types and codes in comparisons.
- DriftCTL detects changes to the order of container commands, ECS placement strategies, Lambda layers and load balancer actions.
- The scanner rejects malformed inventories, incomplete ECS responses and S3 settings that lack a parent bucket in Terraform state.
- Resource matching and tag filters now handle more differences between Terraform and AWS. This reduces false alerts for supported resources.
- IAM warnings distinguish service permissions from full administrator access. Conditional wildcard grants prompt a review.
- If AWS no longer lists a resource, the report recommends investigating its absence before restoring it.
- The scanner reads Terraform output as UTF-8 and reports invalid output clearly.

### Reports and audit logs

- New reports, terminal output and audit logs omit the values of Lambda environment variables, ECS container settings and EventBridge targets.
- DriftCTL rejects output paths that overlap the inputs or each other.
- Concurrent scans take turns writing to the audit log. If the audit write fails, the previous report stays in place.

Keep earlier reports and logs private. Upgrading leaves existing files unchanged.

### Compatibility

DriftCTL requires Python 3.11 or later and `boto3>=1.36,<2`.

### GitHub Actions

- When enabled, [scheduled AWS lab scans](GITHUB_ACTIONS.md#step-8-monitor-the-aws-lab-every-six-hours) send a Slack confirmation for clean results. The schedule stays off by default.
- Live Slack messages include the GitHub run number. [See the scheduled results](screenshots/README.md#57---scheduled-aws-scan-in-slack) for examples.

If you copied the workflow from version 1.2.0, [update the workflow and its scripts together](GITHUB_ACTIONS.md#3g-prepare-the-workflow-files). Upgrading the Python package leaves your workflow unchanged.

## [1.2.0](https://github.com/heyohjayy/DriftCTL/releases/tag/v1.2.0) - 2026-12-24

Install the [DriftCTL command](https://pypi.org/project/drift-control/1.2.0/) from PyPI. GitHub Actions uses separate workflow files. See the [version 1.2.0 guide](https://github.com/heyohjayy/DriftCTL/blob/v1.2.0/docs/GITHUB_ACTIONS.md) for this release or the [current guide](GITHUB_ACTIONS.md) for changes on `main`.

### Added

- Run [sample scans in GitHub Actions](GITHUB_ACTIONS.md) on demand without AWS credentials. An optional schedule repeats the clean sample every six hours.
- Download the Markdown report and JSONL audit log for seven days after a successful sample scan. Sample alerts list findings by severity.
- [Scan the live AWS lab](GITHUB_ACTIONS.md#2-scan-the-live-aws-lab) with temporary, read-only credentials. Compare one VPC and one security group in Ireland with Terraform state in S3. Only clean scans publish a report and audit log.
- The [version 1.2.0 lab workflow](https://github.com/heyohjayy/DriftCTL/blob/v1.2.0/.github/workflows/aws-lab-scan.yml) includes an optional six-hour schedule. In this release, scheduled runs alert Slack on drift or failure. Only manual runs can send a clean confirmation.

### Fixed

- The Python module now reports the correct package version.

## [1.0.1](https://github.com/heyohjayy/DriftCTL/releases/tag/v1.0.1) - 2026-10-16

- Install DriftCTL from [PyPI](https://pypi.org/project/drift-control/1.0.1/) with `pipx install drift-control` without cloning the repository.
- Run `driftctl init` to create a `driftctl.toml` configuration file without storing credentials.

## [1.0.0](https://github.com/heyohjayy/DriftCTL/releases/tag/v1.0.0) - 2026-10-15

The first stable release compares Terraform state with live AWS resources. DriftCTL leaves AWS resources and Terraform state unchanged.

- Filter resources by tag and identify missing, unmanaged or modified resources.
- Review each finding's severity and recommended action in a Markdown report.
- Track scan events in a JSONL audit log. Keep an independent copy to detect deletion of the log or its final entries.
- Use the default scan exit codes in scripts. A completed scan returns `0` for no findings or `2` for drift. A scan failure returns `1`. See the [current exit code guide](USAGE.md#7-read-the-results) for argument errors and severity thresholds.
