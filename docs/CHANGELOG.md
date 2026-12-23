# Changelog

## Unreleased

### Added

- Run [sample scans in GitHub Actions](GITHUB_ACTIONS.md) on demand without AWS credentials. An optional schedule repeats the clean sample every six hours.
- Download the Markdown report and JSONL audit log from GitHub for seven days after a successful scan.
- Send one Slack message per scan with findings in order of severity, highest first. Failure alerts link to the run. Clean confirmations are optional.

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
- Use exit codes in scripts. `0` means a clean scan, `1` means an incomplete scan and `2` means drift detected.
