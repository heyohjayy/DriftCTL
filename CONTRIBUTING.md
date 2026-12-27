# Contributing to DriftCTL

DriftCTL compares Terraform state with AWS. You can contribute code, tests, documentation or examples.

By submitting a contribution for inclusion in DriftCTL, you agree to license that contribution under the [GNU Affero General Public License v3.0](LICENSE), unless you explicitly state otherwise in writing.

## Useful contributions

- Support for additional AWS resource types through Terraform adapters, read-only AWS collectors, normalization, detection rules, and tests.
- Severity, impact, explanation, and remediation policies that remain conservative when the available data cannot establish risk reliably.
- Test fixtures and regression tests for Terraform-state or AWS-inventory edge cases.
- Documentation improvements, including first-use guidance, production scanning guidance, and sanitized validation evidence.
- Non-production validation infrastructure that is short-lived, cost-aware, and easy to clean up.

## Before you start

Open or review an issue before a substantial change. Keep credentials, state files, private infrastructure details and unredacted screenshots out of issues, branches, commits and pull requests.

Keep the [scanner read-only](docs/ARCHITECTURE.md#read-only-safety-boundary). It reads recorded state with `terraform show -json`. Do not add AWS write calls or make the scanner run `terraform init`, `terraform plan`, `terraform apply`, `terraform refresh` or `terraform destroy`.

The [GitHub Actions lab](docs/ARCHITECTURE.md#remote-state-and-live-monitoring) installs a provider in a separate preparation step with the backend disabled. Only the operator creates, changes or removes lab resources.

## Development workflow

1. Fork the repository. Replace `YOUR_USERNAME` with the owner of your fork. Run these commands in your terminal.

   ```bash
   git clone https://github.com/YOUR_USERNAME/DriftCTL.git
   cd DriftCTL
   ```

2. Run this command to create a branch for the change.

   ```bash
   git switch -c feature/short-description
   ```

3. Use Python 3.11 or later. Follow [Create a Python environment](docs/VALIDATION.md#2-create-a-python-environment) through activation, then return here.

4. From the repository root, run this command to install DriftCTL and its development dependencies.

   ```bash
   python -m pip install -e ".[dev]"
   ```

5. Keep the change focused. Parse Terraform and AWS responses in [adapters](docs/ARCHITECTURE.md#components). Compare the resulting resources in the detector.

6. Add tests for each behavior change. For a new resource type, cover [all stages of the comparison](docs/ARCHITECTURE.md#extending-aws-coverage). Run this command to test the project.

   ```bash
   python -m pytest
   ```

7. Run this command to find whitespace errors in your local edits.

   ```bash
   git diff --check
   ```

## AWS and Terraform safety

Use a dedicated test account for live validation. Give the local scanner the [read-only inventory policy](infra/iam/driftctl-read-only-policy.json). The [GitHub Actions lab role](docs/GITHUB_ACTIONS.md#3c-create-the-read-only-policy) uses a different policy for its two resources and S3 state.

Use a separate operator identity for Terraform and deliberate test changes. Review the plan before creating resources. Restore each change and [remove temporary resources and access](docs/VALIDATION.md#7-clean-up-the-lab) after testing.

## Pull requests

Before you open a pull request, review your changes.

- Explain the problem and the behavior your change adds or corrects.
- Include relevant test results.
- For screenshots, use a numbered filename that describes the test, such as `NN-clean-scan.png`. Use the next available number and omit internal planning labels.
- Update the affected guides. Put each screenshot under the step it demonstrates and link it from the [evidence index](docs/screenshots/README.md).
- Keep commits focused and use clear, descriptive commit messages.
- Do not include generated reports, audit logs, Terraform plans, credentials, or private infrastructure data.
