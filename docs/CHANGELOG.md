# Changelog

## Unreleased

- When enabled, [scheduled AWS lab scans](GITHUB_ACTIONS.md#step-8-monitor-the-aws-lab-every-six-hours) now send a Slack confirmation for clean results. The schedule stays off by default.
- Live Slack messages now include the GitHub run number. [See the scheduled results](screenshots/README.md#57---scheduled-aws-scan-in-slack) for examples.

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
