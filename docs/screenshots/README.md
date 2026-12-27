# DriftCTL evidence index

Find a screenshot by the task you want to compare. The guides show each screenshot beside the step that produced it.

| Evidence | Screenshots | Instructions |
| --- | --- | --- |
| [Local setup and offline scan](#local-setup-and-offline-scan) | 01a to 03c | [Install and test from source](../VALIDATION.md#1-clone-the-repository) |
| [Network, IAM and DNS tests](#network-iam-and-dns-tests) | 04a to 11 | [Prepare the validation lab](../VALIDATION.md#5-prepare-a-non-production-validation-environment) |
| [Load balancer, database and routing tests](#load-balancer-database-and-routing-tests) | 12 to 17 | [Tests 8 to 10](../VALIDATION.md#application-facing-infrastructure-validation) |
| [ECS, Lambda and EKS tests](#ecs-lambda-and-eks-tests) | 18 to 30 | [Choose the tests](../VALIDATION.md#choose-the-tests) |
| [Sample scans and Slack alerts](#sample-scans-and-slack-alerts) | 31 to 36 | [Compare the sample results](../GITHUB_ACTIONS.md#step-5-compare-your-results-with-the-screenshots) |
| [AWS permissions and Terraform state in S3](#aws-permissions-and-terraform-state-in-s3) | 37 to 42 | [Set up the S3 backend](../GITHUB_ACTIONS.md#step-1-configure-remote-terraform-state) |
| [GitHub authentication with AWS](#github-authentication-with-aws) | 43 to 47 | [Configure OpenID Connect](../GITHUB_ACTIONS.md#step-3-configure-github-authentication-with-aws) |
| [Live AWS lab scans](#live-aws-lab-scans) | 48 to 51 | [Run the live scan](../GITHUB_ACTIONS.md#step-4-run-the-live-aws-lab-scan) |
| [Live AWS notifications in Slack](#live-aws-notifications-in-slack) | 52 to 57 | [Test Slack delivery](../GITHUB_ACTIONS.md#step-7-send-a-live-aws-result-to-slack) or [verify a scheduled scan](../GITHUB_ACTIONS.md#8c-verify-the-first-scheduled-scan) |

These screenshots record earlier tests. Use the linked instructions for current commands, profiles and branch names. For your own AWS environment, start with the [usage guide](../USAGE.md#6-choose-your-first-scan).

## Local setup and offline scan

The [offline example](../VALIDATION.md#4-run-the-safe-offline-demonstration) uses two local files. Its results differ from the GitHub Actions samples in screenshots 31 to 36.

### 01a - Local Python environment setup

Screenshots 01a and 01b show an earlier build. Follow the [current installation steps](../VALIDATION.md#2-create-a-python-environment) for the package and commands.

![The terminal shows the Python environment used for local testing.](01a-local-environment-setup.png)

### 01b - DriftCTL installation

![The terminal shows the installation of DriftCTL in the project environment.](01b-local-environment-setup.png)

### 02 - Automated tests passing

![The automated tests passed in the checkout used for this run.](02-tests-passing.png)

### 03a - Offline drift summary

![The offline scan lists four expected resources, six live resources and seven findings.](03a-offline-drift-summary.png)

### 03b - Offline drift findings, middle section

![The middle of the offline report shows differences between the two sample files.](03b-offline-drift-findings-middle.png)

### 03c - Offline drift findings, final section

![The end of the offline scan shows the remaining findings and recommendations.](03c-offline-drift-findings-end.png)

## Network, IAM and DNS tests

The [baseline](../VALIDATION.md#interpret-the-baseline) is the result before a test change. Compare it with the scan after the operator restores the original settings.

### 04a - Read-only AWS profile verification

![The AWS CLI identifies the read-only profile used for the test.](04a-read-only-profile-verification.png)

### 04b - Clean scoped live baseline

![The live scan reports no drift for resources that match the selected tag.](04b-live-baseline-scan.png)

### 05 - Minor VPC tag drift

![DriftCTL reports a minor change to a VPC tag.](05-minor-tag-drift.png)

### 06 - Unmanaged in-scope security group

![The scan finds an extra security group in AWS that matches the tag filter.](06-unmanaged-resource.png)

### 07 - Critical public SSH drift

![A rule that allows public SSH access produces a critical finding.](07-critical-security-drift.png)

### 08 - Severe private route drift

![A change to the private route table produces a severe finding.](08-severe-private-route-drift.png)

### 09 - IAM policy attachment drift

![The live IAM role has a policy attachment that Terraform did not record.](09-iam-policy-drift.png)

### 10 - Route 53 record drift

![The live Route 53 record differs from the value in Terraform state.](10-route53-record-drift.png)

### 11 - Clean scan after initial remediation

![The scan reports no drift after the original settings are restored.](11-clean-after-remediation.png)

## Load balancer, database and routing tests

These tests used a separate environment. The [current validation lab](../../infra/terraform/live-validation/README.md) omits the load balancer, RDS instance and NAT gateway.

### 12 - Application infrastructure read-only access

![The read-only profile can inspect NAT gateways, Application Load Balancers and RDS instances.](12-application-read-only-access.png)

### 13 - Application infrastructure clean baseline

![The scan reports no drift for the application resources before testing.](13-application-clean-baseline.png)

### 14 - Target group health-check drift

![The change to the target group health check path produces a moderate finding.](14-target-group-drift.png)

### 15 - RDS deletion-protection drift

![Disabling RDS deletion protection produces a severe finding.](15-rds-deletion-protection-drift.png)

### 16 - Private route drift

![The private default route points to an internet gateway instead of the recorded NAT gateway.](16-private-nat-route-drift.png)

### 17 - Application infrastructure clean after remediation

![The application scan reports no drift after the original settings are restored.](17-application-clean-after-remediation.png)

## ECS, Lambda and EKS tests

The validation lab includes an optional [Fargate service](../VALIDATION.md#ecs-on-fargate-validation). The tests for [ECS on EC2](../VALIDATION.md#ecs-on-ec2-validation), [Lambda](../VALIDATION.md#lambda-serverless-validation) and [EKS](../VALIDATION.md#eks-managed-node-group-validation) used separate projects.

### 18 - ECS Fargate clean baseline

![The Fargate service matches Terraform state before testing.](18-ecs-fargate-clean-baseline.png)

### 19 - CloudWatch log retention drift

The earlier test shortened retention. The [current test](../VALIDATION.md#test-11-find-a-cloudwatch-log-retention-change) increases retention from seven to 14 days. Expect a minor finding for that change.

![An earlier test reduced CloudWatch log retention from seven days to one and produced a moderate finding.](19-cloudwatch-log-retention-drift.png)

### 20 - ECS service desired-count drift

![The Fargate service has zero desired tasks instead of one. The finding shows high availability impact.](20-ecs-service-desired-count-drift.png)

### 21 - ECS Fargate clean after remediation

![The Fargate scan reports no drift after the service and log settings are restored.](21-ecs-fargate-clean-after-remediation.png)

### 22 - ECS on EC2 clean baseline

![The ECS service on EC2 matches Terraform state before testing.](22-ecs-ec2-clean-baseline.png)

### 23 - ECS capacity-provider drift

![The capacity provider target changed from 100 to 90. DriftCTL reports moderate drift.](23-ecs-ec2-capacity-provider-drift.png)

### 24 - ECS on EC2 clean after remediation

![The ECS scan on EC2 reports no drift after the target returns to its original value.](24-ecs-ec2-clean-after-remediation.png)

### 25 - Lambda clean baseline

![The Lambda function matches Terraform state before testing.](25-lambda-clean-baseline.png)

### 26 - Lambda memory drift

![Increasing the Lambda memory setting from 128 MB to 256 MB produces a moderate finding.](26-lambda-memory-drift.png)

### 27 - Lambda clean after remediation

![The scan reports no drift after the original Lambda memory setting is restored.](27-lambda-clean-after-remediation.png)

### 28 - EKS clean baseline

![The EKS scan reports no drift before the test.](28-eks-clean-baseline.png)

### 29 - EKS managed node-group label drift

![A label change on an EKS managed node group produces a moderate finding.](29-eks-node-group-label-drift.png)

### 30 - EKS clean after remediation

![The EKS scan reports no drift after the original labels are restored.](30-eks-clean-after-remediation.png)

## Sample scans and Slack alerts

The [sample workflow](../GITHUB_ACTIONS.md#1-run-a-dry-scan-with-github-actions) uses sample files. When you enable delivery, it sends test messages to a real Slack channel. It needs no AWS credentials.

### 31 - Clean scan confirmation in Slack

![Slack confirms one expected resource, one live resource and zero findings.](31-slack-clean-confirmation.png)

### 32 - Minor and moderate drift in Slack

![Slack shows a minor ownership change and a moderate inbound rule change.](32-slack-minor-moderate-drift.png)

### 33 - Severe and critical drift in Slack

![Slack shows a missing security group and public SSH access in two separate scans.](33-slack-severe-critical-drift.png)

### 34 - Critical drift report and remediation plan

![The critical report shows port 22 open to any IPv4 address and lists the steps for review.](34-critical-drift-report.png)

### 35 - Mixed severity drift in one Slack alert

![One Slack message lists critical, moderate and minor drift in order of severity.](35-slack-mixed-severity-drift.png)

### 36 - Intentional scan failure in Slack

![Slack reports the intentional scan failure and links to the workflow run.](36-slack-scan-failure.png)

## AWS permissions and Terraform state in S3

These screenshots show the [local setup for live monitoring](../GITHUB_ACTIONS.md#step-2-configure-aws-permissions). They cover IAM permissions, bucket access, the lab network and its state in S3.

> [!NOTE]
> We created this AWS account for testing and plan to close it after the lab.
> The screenshots show the lab account ID, IAM user ID, bucket name, resource IDs and local Windows paths.
> Use your own values when you follow the steps.

### 37 - IAM policy attachment

![IAM reports one policy added and shows three policies attached directly to the lab user.](37-iam-policy-attached.png)

### 38 - Terraform S3 backend configuration

![PowerShell displays the development state key, Ireland Region, encryption and lock settings in backend.tf.](38-terraform-s3-backend.png)

### 39 - AWS identity and empty bucket

![PowerShell shows the lab user and a count of zero objects in the new S3 bucket.](39-s3-bucket-access.png)

### 40 - Terraform S3 initialization and first plan

The [backend test](../GITHUB_ACTIONS.md#test-the-connection) ran before the lab contained any resource definitions.

![Terraform connects to S3, shows the default workspace, validates the configuration and reports no changes.](40-terraform-s3-initialization.png)

### 41 - Terraform plan for the lab network

![Terraform plans two additions, no changes and no deletions, then saves the plan.](41-terraform-network-plan.png)

### 42 - Lab resources and remote state

![Terraform creates the VPC and security group. S3 lists development/terraform.tfstate and the next plan reports no changes.](42-terraform-s3-state-baseline.png)

## GitHub authentication with AWS

The first [OpenID Connect (OIDC) test](../GITHUB_ACTIONS.md#step-3-configure-github-authentication-with-aws) used a temporary branch. Use your default branch in the workflow, GitHub environment and AWS trust policy.

### 43 - GitHub environment branch rule

![GitHub limits aws-drift-lab to one branch and allows no tags.](43-github-environment-branch.png)

### 44 - GitHub OpenID Connect provider

![The IAM form shows the GitHub provider URL and sts.amazonaws.com as the audience.](44-aws-oidc-provider.png)

### 45 - Read permissions for the lab

![The IAM policy summary shows limited EC2 access in Ireland and read access to the S3 state file.](45-aws-oidc-permissions.png)

### 46 - Trust policy for the GitHub Actions role

![The Trust relationships tab shows the GitHub repository, environment, branch and audience for the role.](46-aws-oidc-trust.png)

### 47 - GitHub environment variables

![GitHub lists AWS_ROLE_ARN and TF_STATE_BUCKET under Environment variables and shows no environment secrets.](47-github-environment-variables.png)

## Live AWS lab scans

The first lab scans used a temporary branch. To repeat the test, [start a manual scan](../GITHUB_ACTIONS.md#start-a-manual-scan) on the default branch. Compare the counts in the report and the run summary.

### 48 - Clean AWS lab report

The [live scan](https://github.com/heyohjayy/DriftCTL/actions/runs/51568434744) compared the lab VPC and security group in Ireland with their Terraform state in S3. See [how to read the result](../GITHUB_ACTIONS.md#step-5-read-the-scan-result).

![DriftCTL report showing two expected resources, two live resources and no drift.](48-live-aws-clean-report.png)

### 49 - Clean AWS lab scan in GitHub Actions

The [GitHub Actions summary](https://github.com/heyohjayy/DriftCTL/actions/runs/51568434744) shows the same counts as the report in screenshot 48. See [how to run the scan again](../GITHUB_ACTIONS.md#start-a-manual-scan).

![GitHub Actions shows a clean live AWS lab scan in Ireland with two expected resources, two live resources, zero findings and one artifact.](49-live-aws-clean-summary.png)

### 50 - Live AWS tag drift

The [temporary tag change](../GITHUB_ACTIONS.md#change-the-tag-and-look-for-one-finding) produced one finding. The job succeeded and kept the detailed finding private.

![GitHub Actions attempt 2 reports two expected resources, two live resources, one finding and no public artifact.](50-live-aws-tag-drift.png)

### 51 - Clean AWS scan after tag restoration

After we [restored the original tag](../GITHUB_ACTIONS.md#restore-the-tag-and-remove-temporary-access), DriftCTL reported zero findings and published the clean report and audit log.

![GitHub Actions attempt 3 reports two expected resources, two live resources, zero findings and one artifact.](51-live-aws-clean-after-restore.png)

## Live AWS notifications in Slack

Screenshots 52 to 56 show manual tests. [Screenshot 57](#57---scheduled-aws-scan-in-slack) shows three scheduled results. The schedule is now off.

### 52 - Successful scan and Slack delivery

In [this GitHub Actions run](https://github.com/heyohjayy/DriftCTL/actions/runs/51577794885), the `scan` job compared the lab resources with Terraform state. The `notify` job sent the result to Slack. See [how to confirm delivery](../GITHUB_ACTIONS.md#7c-confirm-delivery).

![GitHub Actions shows that scan and notify succeeded and that the run produced one artifact.](52-live-aws-slack-workflow.jpg)

### 53 - Clean AWS lab result in Slack

This earlier message in `#drift-alerts` shows two expected resources, two live resources and zero findings in Ireland. The **View workflow run** link opens the run in screenshot 52. Newer messages include the run number, as shown in screenshot 57.

![The clean Slack notification includes links to the report, audit log and GitHub run.](53-live-aws-slack-clean.jpg)

### 54 - Live AWS drift alert in Slack

The lower message in `#drift-alerts` shows one finding after we changed the security group's `Name` tag. The earlier clean message shows zero findings. See [how to test a live drift alert](../GITHUB_ACTIONS.md#test-a-live-drift-alert-optional).

![Slack shows the earlier clean result above the drift alert with one finding.](54-live-aws-slack-drift.png)

### 55 - GitHub Actions run for the drift alert

The **View workflow run** link in screenshot 54 opens [the drift run](https://github.com/heyohjayy/DriftCTL/actions/runs/51593665988). The scan found one change and Slack accepted the alert. GitHub kept the details private and published no artifact.

![Both scan and notify succeeded. The summary lists two expected resources, two live resources and one finding.](55-live-aws-drift-workflow.png)

### 56 - Clean AWS scan after the Slack test

After we [restored the original tag](../GITHUB_ACTIONS.md#restore-the-lab-after-the-slack-test), the [recovery run](https://github.com/heyohjayy/DriftCTL/actions/runs/51593934811) reported zero findings. We turned Slack off for this run, so GitHub skipped `notify`.

![The clean scan shows zero findings and one artifact with the report and audit log.](56-live-aws-clean-after-slack-test.png)

### 57 - Scheduled AWS scan in Slack

The three messages in `#drift-alerts` came from scheduled scans of the lab in Ireland (`eu-west-1`). The times below are West Africa Time (WAT).

| Date | GitHub run | Slack delivery |
| --- | --- | --- |
| December 26, 2026 | [#15](https://github.com/heyohjayy/DriftCTL/actions/runs/52014433793) | 22:56 |
| December 27, 2026 | [#16](https://github.com/heyohjayy/DriftCTL/actions/runs/52065216896) | 06:52 |
| December 27, 2026 | [#17](https://github.com/heyohjayy/DriftCTL/actions/runs/52115493862) | 14:27 |

![Slack shows runs #15, #16 and #17. Each message lists two expected resources, two live resources and zero findings.](57-scheduled-aws-scan-slack.png)

The [delivery log](../VALIDATION.md#scheduled-aws-scans-and-slack-delivery) gives the exact times. Follow [step 8c](../GITHUB_ACTIONS.md#8c-verify-the-first-scheduled-scan) to match a Slack message to a scheduled run.
