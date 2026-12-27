# Screenshot Evidence

This index shows screenshots from DriftCTL setup and validation. Each entry shows the sequential filename followed by the image itself. The screenshots demonstrate local setup, fixture evaluation, read-only AWS access, controlled drift detection, remediation, and clean post-remediation results.

> [!NOTE]
> Screenshots record validation evidence only. For first-time product use against your own Terraform-managed environment, read [`docs/USAGE.md`](../USAGE.md). For the controlled validation procedures behind this evidence, read [`docs/VALIDATION.md`](../VALIDATION.md).

### 01a - Local Python Environment Setup

`01a-local-environment-setup.png`
![01a-local-environment-setup](01a-local-environment-setup.png)

### 01b - DriftCTL Installation

`01b-local-environment-setup.png`
![01b-local-environment-setup](01b-local-environment-setup.png)

### 02 - Automated Tests Passing

`02-tests-passing.png`
![02-tests-passing](02-tests-passing.png)

### 03a - Offline Drift Summary

`03a-offline-drift-summary.png`
![03a-offline-drift-summary](03a-offline-drift-summary.png)

### 03b - Offline Drift Findings, Middle Section

`03b-offline-drift-findings-middle.png`
![03b-offline-drift-findings-middle](03b-offline-drift-findings-middle.png)

### 03c - Offline Drift Findings, Final Section

`03c-offline-drift-findings-end.png`
![03c-offline-drift-findings-end](03c-offline-drift-findings-end.png)

### 04a - Read-Only AWS Profile Verification

`04a-read-only-profile-verification.png`
![04a-read-only-profile-verification](04a-read-only-profile-verification.png)

### 04b - Clean Scoped Live Baseline

`04b-live-baseline-scan.png`
![04b-live-baseline-scan](04b-live-baseline-scan.png)

### 05 - Minor VPC Tag Drift

`05-minor-tag-drift.png`
![05-minor-tag-drift](05-minor-tag-drift.png)

### 06 - Unmanaged In-Scope Security Group

`06-unmanaged-resource.png`
![06-unmanaged-resource](06-unmanaged-resource.png)

### 07 - Critical Public SSH Drift

`07-critical-security-drift.png`
![07-critical-security-drift](07-critical-security-drift.png)

### 08 - Severe Private Route Drift

`08-severe-private-route-drift.png`
![08-severe-private-route-drift](08-severe-private-route-drift.png)

### 09 - IAM Policy Attachment Drift

`09-iam-policy-drift.png`
![09-iam-policy-drift](09-iam-policy-drift.png)

### 10 - Route 53 Record Drift

`10-route53-record-drift.png`
![10-route53-record-drift](10-route53-record-drift.png)

### 11 - Clean Scan After Initial Remediation

`11-clean-after-remediation.png`
![11-clean-after-remediation](11-clean-after-remediation.png)

### 12 - Application Infrastructure Read-Only Access

`12-sprint3b-readonly-access-verification.png` - the dedicated collector profile reads NAT, Application Load Balancer, and RDS resources.

![12-sprint3b-readonly-access-verification](12-sprint3b-readonly-access-verification.png)

### 13 - Application Infrastructure Clean Baseline

`13-sprint3b-clean-live-baseline.png` - clean baseline after application infrastructure is applied.

![13-sprint3b-clean-live-baseline](13-sprint3b-clean-live-baseline.png)

### 14 - Target Group Health-Check Drift

`14-sprint3b-target-group-drift.png` - target-group health-check drift detected as moderate.

![14-sprint3b-target-group-drift](14-sprint3b-target-group-drift.png)

### 15 - RDS Deletion-Protection Drift

`15-sprint3b-rds-deletion-protection-drift.png` - weakened RDS deletion protection detected as severe.

![15-sprint3b-rds-deletion-protection-drift](15-sprint3b-rds-deletion-protection-drift.png)

### 16 - Private Route Drift

`16-sprint3b-private-route-drift.png` - private default route redirected from NAT to internet gateway and detected as severe.

![16-sprint3b-private-route-drift](16-sprint3b-private-route-drift.png)

### 17 - Application Infrastructure Clean After Remediation

`17-sprint3b-clean-after-remediation.png`
![17-sprint3b-clean-after-remediation](17-sprint3b-clean-after-remediation.png)

### 18 - ECS Fargate Clean Baseline

`18-sprint3c1-ecs-fargate-clean-baseline.png`
![18-sprint3c1-ecs-fargate-clean-baseline](18-sprint3c1-ecs-fargate-clean-baseline.png)

### 19 - CloudWatch Log Retention Drift

`19-sprint3c1-cloudwatch-log-retention-drift.png` - retention changed from seven days to one day and detected as moderate drift.

![19-sprint3c1-cloudwatch-log-retention-drift](19-sprint3c1-cloudwatch-log-retention-drift.png)

### 20 - ECS Service Desired-Count Drift

`20-sprint3c1-ecs-service-desired-count-drift.png` - Fargate service scaled from one task to zero and detected with high availability impact.

![20-sprint3c1-ecs-service-desired-count-drift](20-sprint3c1-ecs-service-desired-count-drift.png)

### 21 - ECS Fargate Clean After Remediation

`21-sprint3c1-ecs-fargate-clean-after-remediation.png`
![21-sprint3c1-ecs-fargate-clean-after-remediation](21-sprint3c1-ecs-fargate-clean-after-remediation.png)

### 22 - ECS on EC2 Clean Baseline

`22-sprint3c1-ecs-ec2-clean-baseline.png`
![22-sprint3c1-ecs-ec2-clean-baseline](22-sprint3c1-ecs-ec2-clean-baseline.png)

### 23 - ECS Capacity-Provider Drift

`23-sprint3c1-ecs-ec2-capacity-provider-drift.png` - target capacity changed from 100 to 90 and detected as moderate drift.

![23-sprint3c1-ecs-ec2-capacity-provider-drift](23-sprint3c1-ecs-ec2-capacity-provider-drift.png)

### 24 - ECS on EC2 Clean After Remediation

`24-sprint3c1-ecs-ec2-clean-after-remediation.png`
![24-sprint3c1-ecs-ec2-clean-after-remediation](24-sprint3c1-ecs-ec2-clean-after-remediation.png)

### 25 - Lambda Clean Baseline

`25-sprint3c2-lambda-clean-baseline.png`
![25-sprint3c2-lambda-clean-baseline](25-sprint3c2-lambda-clean-baseline.png)

### 26 - Lambda Memory Drift

`26-sprint3c2-lambda-memory-drift.png` - memory changed from 128 MB to 256 MB and detected as moderate drift.

![26-sprint3c2-lambda-memory-drift](26-sprint3c2-lambda-memory-drift.png)

### 27 - Lambda Clean After Remediation

`27-sprint3c2-lambda-clean-after-remediation.png`
![27-sprint3c2-lambda-clean-after-remediation](27-sprint3c2-lambda-clean-after-remediation.png)

### 28 - EKS Clean Baseline

`28-sprint3c3-eks-clean-baseline.png`
![28-sprint3c3-eks-clean-baseline](28-sprint3c3-eks-clean-baseline.png)

### 29 - EKS Managed Node-Group Label Drift

`29-sprint3c3-eks-node-group-label-drift.png` - a managed node-group label difference detected as moderate drift.

![29-sprint3c3-eks-node-group-label-drift](29-sprint3c3-eks-node-group-label-drift.png)

### 30 - EKS Clean After Remediation

`30-sprint3c3-eks-clean-after-remediation.png`
![30-sprint3c3-eks-clean-after-remediation](30-sprint3c3-eks-clean-after-remediation.png)

## Sprint 4A.2 - GitHub Actions and Slack

The [GitHub Actions walkthrough](../GITHUB_ACTIONS.md#6-compare-your-results-with-the-screenshots) uses sample inventories and a real Slack channel.

### 31 - Clean Scan Confirmation in Slack

`31-sprint4a2-slack-clean-confirmation.png`
![Slack confirms one expected resource, one live resource and zero findings.](31-sprint4a2-slack-clean-confirmation.png)

### 32 - Minor and Moderate Drift in Slack

`32-sprint4a2-slack-minor-moderate-drift.png`
![Slack shows a minor ownership change and a moderate inbound rule change.](32-sprint4a2-slack-minor-moderate-drift.png)

### 33 - Severe and Critical Drift in Slack

`33-sprint4a2-slack-severe-critical-drift.png`
![Slack shows a missing security group and public SSH access in two separate scans.](33-sprint4a2-slack-severe-critical-drift.png)

### 34 - Critical Drift Report and Remediation Plan

`34-sprint4a2-critical-drift-report.png`
![The critical report shows port 22 open to any IPv4 address and lists the steps for review.](34-sprint4a2-critical-drift-report.png)

### 35 - Mixed Severity Drift in One Slack Alert

`35-sprint4a2-slack-mixed-severity-drift.png`
![One Slack message lists critical, moderate and minor drift in order of severity.](35-sprint4a2-slack-mixed-severity-drift.png)

### 36 - Intentional Scan Failure in Slack

`36-sprint4a2-slack-scan-failure.png`
![Slack reports the intentional scan failure and links to the workflow run.](36-sprint4a2-slack-scan-failure.png)

## Sprint 4A.3 - AWS Permissions and Remote Terraform State

These screenshots show the [local setup for live monitoring](../GITHUB_ACTIONS.md#step-2-configure-aws-permissions). They cover IAM permissions, bucket access, the lab network and its state in S3.

> [!NOTE]
> We created this AWS account for testing and plan to close it after the lab.
> The screenshots show the lab account ID, IAM user ID, bucket name, resource IDs and local Windows paths.
> Use your own values when you follow the steps.

### 37 - IAM Policy Attachment

`37-sprint4a3-iam-policy-attached.png`
![IAM reports one policy added and shows three policies attached directly to the lab user.](37-sprint4a3-iam-policy-attached.png)

### 38 - Terraform S3 Backend Configuration

`38-sprint4a3-terraform-s3-backend.png`
![PowerShell displays the development state key, Ireland region, encryption and lock settings in backend.tf.](38-sprint4a3-terraform-s3-backend.png)

### 39 - AWS Identity and Empty Bucket

`39-sprint4a3-s3-bucket-access.png`
![PowerShell shows the lab user and a count of zero objects in the new S3 bucket.](39-sprint4a3-s3-bucket-access.png)

### 40 - Terraform S3 Initialization and First Plan

`40-sprint4a3-terraform-s3-initialization.png`

The [backend test](../GITHUB_ACTIONS.md#test-the-connection) ran before the lab contained any resource definitions.

![Terraform connects to S3, shows the default workspace, validates the configuration and reports no changes.](40-sprint4a3-terraform-s3-initialization.png)

### 41 - Terraform Plan for the Lab Network

`41-sprint4a3-terraform-network-plan.png`

![Terraform plans two additions, no changes and no deletions, then saves the plan.](41-sprint4a3-terraform-network-plan.png)

### 42 - Lab Resources and Remote State

`42-sprint4a3-terraform-s3-state-baseline.png`

![Terraform creates the VPC and security group. S3 lists development/terraform.tfstate and the next plan reports no changes.](42-sprint4a3-terraform-s3-state-baseline.png)

## Sprint 4A.3 - GitHub OIDC Authentication

These screenshots show our first [GitHub and AWS access test](../GITHUB_ACTIONS.md#step-3-configure-github-authentication-with-aws). We used a temporary branch. For the live workflow, use your default branch in both GitHub and the AWS trust policy.

### 43 - GitHub Environment Branch Rule

`43-sprint4a3-github-environment-branch.png`

![GitHub limits aws-drift-lab to one branch and allows no tags.](43-sprint4a3-github-environment-branch.png)

### 44 - GitHub OpenID Connect Provider

`44-sprint4a3-aws-oidc-provider.png`

![The IAM form shows the GitHub provider URL and sts.amazonaws.com as the audience.](44-sprint4a3-aws-oidc-provider.png)

### 45 - Read Permissions for the Lab

`45-sprint4a3-aws-oidc-permissions.png`

![The IAM policy summary shows limited EC2 access in Ireland and read access to the S3 state file.](45-sprint4a3-aws-oidc-permissions.png)

### 46 - Trust Policy for the GitHub Actions Role

`46-sprint4a3-aws-oidc-trust.png`

![The Trust relationships tab shows the GitHub repository, environment, branch and audience for the role.](46-sprint4a3-aws-oidc-trust.png)

### 47 - GitHub Environment Variables

`47-sprint4a3-github-environment-variables.png`

![GitHub lists AWS_ROLE_ARN and TF_STATE_BUCKET under Environment variables and shows no environment secrets.](47-sprint4a3-github-environment-variables.png)

## Sprint 4A.3 - Live AWS Lab Scan

Screenshots 48 to 56 show the lab scans and Slack tests. [Screenshot 57](#57---scheduled-aws-scan-in-slack) shows three scheduled results in Slack.

### 48 - Clean AWS Lab Report

`48-sprint4a3-live-aws-clean-report.png`

The [live scan](https://github.com/heyohjayy/DriftCTL/actions/runs/51568434744) compared the lab VPC and security group in Ireland with their Terraform state in S3. See [how to read the result](../GITHUB_ACTIONS.md#step-5-read-the-scan-result).

![DriftCTL report showing two expected resources, two live resources and no drift.](48-sprint4a3-live-aws-clean-report.png)

### 49 - Clean AWS Lab Scan in GitHub Actions

`49-sprint4a3-live-aws-clean-summary.png`

The [GitHub Actions summary](https://github.com/heyohjayy/DriftCTL/actions/runs/51568434744) shows the same counts as the report in screenshot 48. See [how to run the scan again](../GITHUB_ACTIONS.md#run-the-scan-again-in-the-driftctl-lab).

![GitHub Actions shows a clean live AWS lab scan in Ireland with two expected resources, two live resources, zero findings and one artifact.](49-sprint4a3-live-aws-clean-summary.png)

### 50 - Live AWS Tag Drift

`50-sprint4a3-live-aws-tag-drift.png`

The [temporary tag change](../GITHUB_ACTIONS.md#change-the-tag-and-look-for-one-finding) produced one finding. The job succeeded and kept the detailed finding private.

![GitHub Actions attempt 2 reports two expected resources, two live resources, one finding and no public artifact.](50-sprint4a3-live-aws-tag-drift.png)

### 51 - Clean AWS Scan After Tag Restoration

`51-sprint4a3-live-aws-clean-after-restore.png`

After we [restored the original tag](../GITHUB_ACTIONS.md#restore-the-tag-and-remove-temporary-access), DriftCTL reported zero findings and published the clean report and audit log.

![GitHub Actions attempt 3 reports two expected resources, two live resources, zero findings and one artifact.](51-sprint4a3-live-aws-clean-after-restore.png)

## Sprint 4A.3 - Live AWS Notifications in Slack

### 52 - Successful Scan and Slack Delivery

`52-sprint4a3-live-aws-slack-workflow.jpg`

In [this GitHub Actions run](https://github.com/heyohjayy/DriftCTL/actions/runs/51577794885), the `scan` job compared the lab resources with Terraform state. The `notify` job sent the result to Slack. See [how to confirm delivery](../GITHUB_ACTIONS.md#7c-confirm-delivery).

![GitHub Actions shows that scan and notify succeeded and that the run produced one artifact.](52-sprint4a3-live-aws-slack-workflow.jpg)

### 53 - Clean AWS Lab Result in Slack

`53-sprint4a3-live-aws-slack-clean.jpg`

The message in `#drift-alerts` shows two expected resources, two live resources and zero findings in Ireland. The **View workflow run** link opens the run in screenshot 52.

![The clean Slack notification includes links to the report, audit log and GitHub run.](53-sprint4a3-live-aws-slack-clean.jpg)

### 54 - Live AWS Drift Alert in Slack

`54-sprint4a3-live-aws-slack-drift.png`

The lower message in `#drift-alerts` shows one finding after we changed the security group's `Name` tag. The earlier clean message shows zero findings. See [how to test a live drift alert](../GITHUB_ACTIONS.md#test-a-live-drift-alert-optional).

![Slack shows the earlier clean result above the drift alert with one finding.](54-sprint4a3-live-aws-slack-drift.png)

### 55 - GitHub Actions Run for the Drift Alert

`55-sprint4a3-live-aws-drift-workflow.png`

The **View workflow run** link in screenshot 54 opens [the drift run](https://github.com/heyohjayy/DriftCTL/actions/runs/51593665988). The scan found one change and Slack accepted the alert. GitHub kept the details private and published no artifact.

![Both scan and notify succeeded. The summary lists two expected resources, two live resources and one finding.](55-sprint4a3-live-aws-drift-workflow.png)

### 56 - Clean AWS Scan After the Slack Test

`56-sprint4a3-live-aws-clean-after-slack-test.png`

After we [restored the original tag](../GITHUB_ACTIONS.md#restore-the-lab-after-the-slack-test), the [recovery run](https://github.com/heyohjayy/DriftCTL/actions/runs/51593934811) reported zero findings. We turned Slack off for this run, so GitHub skipped `notify`.

![The clean scan shows zero findings and one artifact with the report and audit log.](56-sprint4a3-live-aws-clean-after-slack-test.png)

### 57 - Scheduled AWS Scan in Slack

`57-sprint4a3-scheduled-aws-scan-slack.png`

The three messages in `#drift-alerts` came from scheduled scans of the lab in Ireland (`eu-west-1`). The times below are West Africa Time (WAT).

| Date | GitHub run | Slack delivery |
| --- | --- | --- |
| December 26, 2026 | [#15](https://github.com/heyohjayy/DriftCTL/actions/runs/52014433793) | 22:56 |
| December 27, 2026 | [#16](https://github.com/heyohjayy/DriftCTL/actions/runs/52065216896) | 06:52 |
| December 27, 2026 | [#17](https://github.com/heyohjayy/DriftCTL/actions/runs/52115493862) | 14:27 |

![Slack shows runs #15, #16 and #17. Each message lists two expected resources, two live resources and zero findings.](57-sprint4a3-scheduled-aws-scan-slack.png)

See the [Sprint 4A.3 validation record](../VALIDATION.md#sprint-4a3---scheduled-aws-scan-and-slack-delivery) for the delivery log. Follow [step 8c](../GITHUB_ACTIONS.md#8c-verify-the-first-scheduled-scan) to match a Slack message to a scheduled run.
