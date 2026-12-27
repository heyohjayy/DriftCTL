# Live validation infrastructure

Use this configuration in a dedicated test account for the [controlled validation exercises](../../../docs/VALIDATION.md#choose-the-tests). Terraform creates the infrastructure. DriftCTL compares the recorded state with AWS using a separate read-only identity.

For the two-resource GitHub Actions lab, use [the S3 lab instructions](../../../docs/GITHUB_ACTIONS.md#2-scan-the-live-aws-lab). The workflow rejects this larger configuration.

## What it creates

| Default resources | Details |
| --- | --- |
| [Network](networking.tf) | One `10.30.0.0/16` VPC with two public and two private subnets. The configuration uses the first two available Availability Zones. |
| Routing | An internet gateway and a public route table with a default internet route. The private route table has no default internet route. |
| Private network access control list | Both private subnets use the same list. It allows traffic from the VPC range and outbound IPv4 traffic. |
| [Private DNS](route53.tf) | A private Route 53 hosted zone and an A record named `api` in that zone. The record points to `10.30.2.10`. The configuration does not create a server at that address. |
| [EC2 identity](access.tf) | An IAM role, the `AmazonSSMManagedInstanceCore` policy attachment and an instance profile. Terraform creates all three even when the EC2 instance is off. |

The [EC2 configuration](compute.tf) also looks up an Ubuntu 22.04 image during planning, even when the instance is off. The operator needs permission to read the image and available zones.

### Optional resources

Both options start at `false`. Enable only what the selected test needs. Each option creates a security group that permits outbound IPv4 traffic and has no inbound rules.

| Variable | What changes when you set it to `true` |
| --- | --- |
| `enable_ec2_validation_instance` | Creates an Ubuntu EC2 instance in a public subnet with a public IPv4 address. It uses the instance profile for Systems Manager. The default type is `t3.micro`. The configuration supplies no SSH key. |
| `enable_ecs_fargate_validation` | Creates an [ECS cluster and service](ecs.tf), a task definition, task and execution roles, a policy attachment and a CloudWatch log group. Each task gets a public IPv4 address. The default is one task. Logs expire after seven days. |

The reference omits the NAT gateway, Elastic IP, Application Load Balancer and RDS instance shown in [earlier tests](../../../docs/screenshots/README.md#load-balancer-database-and-routing-tests). Use the [test requirements](../../../docs/VALIDATION.md#choose-the-tests) to decide which exercises apply.

## Costs and cleanup

> [!WARNING]
> Review the [Route 53 hosted zone charges](https://aws.amazon.com/route53/pricing/) before applying the default configuration. Both compute options can stay off and the private zone can still incur charges.
>
> Keep the private zone exclusive to this lab. The [zone definition](route53.tf) sets `force_destroy = true`. Removing the zone can [delete records created outside Terraform](https://github.com/hashicorp/terraform-provider-aws/blob/v5.100.0/website/docs/r/route53_zone.html.markdown).

If you enable compute, review [EC2](https://aws.amazon.com/ec2/pricing/on-demand/), [EBS storage](https://aws.amazon.com/ebs/pricing/), [Fargate](https://aws.amazon.com/fargate/pricing/), [CloudWatch Logs](https://aws.amazon.com/cloudwatch/pricing/) and [public IPv4 pricing](https://aws.amazon.com/vpc/pricing/). Reducing the task count to zero leaves the service and log group in place.

To remove only the optional resources, set the corresponding switches to `false`. Review a new plan before applying it. The default resources remain. To remove the entire disposable lab, follow [the cleanup procedure](../../../docs/VALIDATION.md#remove-a-disposable-terraform-lab). Inspect the private zone first. Keep the state and operator access until cleanup succeeds.

## Start safely

Use Terraform 1.6 or later and the [locked AWS provider](.terraform.lock.hcl). Open two terminals in `infra/terraform/live-validation` in a fresh checkout. Follow the [operator and scanner setup](../../../docs/VALIDATION.md#configure-read-only-aws-access) before using AWS. Run the commands below in the operator terminal.

### 1. Choose local values

Review [terraform.tfvars.example](terraform.tfvars.example) and [variables.tf](variables.tf). Terraform reads these [local overrides](https://developer.hashicorp.com/terraform/language/values/variables) from `terraform.tfvars`. If the file already exists, review it and skip the copy.

In PowerShell, run this block to create the file without replacing an existing file.

```powershell
if (Test-Path -LiteralPath ./terraform.tfvars) {
    throw 'Review the existing terraform.tfvars first.'
} else {
    Copy-Item -LiteralPath ./terraform.tfvars.example -Destination ./terraform.tfvars -ErrorAction Stop
}
```

In Bash or Zsh, run this command instead.

```bash
cp -i terraform.tfvars.example terraform.tfvars
```

If prompted to overwrite a file, decline. Open `terraform.tfvars` and review each value.

| Variable | What to choose |
| --- | --- |
| `aws_region` | The lab Region. The default is Ireland (`eu-west-1`). You need two available zones. |
| `project_tag` | Choose a value unique to this lab. The example uses `Test`. For this value, scan with `--tag Project=Test`. The two-resource example uses `Project=DriftCTLExample` in a separate project. |
| `validation_prefix` | A unique prefix for named resources. Review it before the first apply to avoid collisions. |
| `private_zone_name` | A private DNS name reserved for the lab. Keep other projects' records out of this zone. |
| `enable_ec2_validation_instance` and `enable_ecs_fargate_validation` | Keep both `false` for the default lab. |
| `ec2_instance_type` | Optional. To change the default, add this variable to your local file. Choose a type compatible with the x86-64 image. |
| `ecs_desired_count` | The task count for the optional service. The default is `1`. |

### 2. Inspect the workspace

Run these commands one at a time. Stop if a command fails or Terraform requests state migration.

```shell
aws sts get-caller-identity
terraform init -input=false -lockfile=readonly
terraform validate
terraform workspace show
```

Expect the approved operator in the test account, a valid configuration and the `default` workspace. This reference uses local state. Keep the directory private and retain it through cleanup.

Run this command to look for existing state.

```shell
terraform state list
```

A fresh directory can report that no state file exists. Continue only if you expected a new project. Stop on existing resources, access errors or an unfamiliar workspace.

### 3. Review the plan

Run this command to preview the changes. It reads AWS data and leaves the resources unchanged.

```shell
terraform plan -input=false
```

Compare the additions with [What it creates](#what-it-creates). For a new lab, stop if the plan changes or deletes existing resources. Make sure that each optional resource matches your choices.

For a configuration review, stop here. To deploy the lab, follow [Apply the reviewed configuration](../../../docs/VALIDATION.md#apply-the-reviewed-configuration). Terraform generates a fresh plan. Review it again before approval.

### 4. Scan an applied lab

In the scan terminal, [test state access](../../../docs/VALIDATION.md#make-sure-terraform-can-read-the-lab-state). Replace the profile, Region and `Project=Test` below with your chosen values. Run this command from the same directory.

```shell
driftctl scan --terraform-dir . --profile driftctl-readonly --region eu-west-1 --tag Project=Test --report driftctl-output/live-report.md --audit driftctl-output/events.jsonl
```

Look for `Scan complete`. Read [the baseline criteria](../../../docs/VALIDATION.md#interpret-the-baseline) before changing anything. If either resource count is unexpectedly zero, review the tag, Region and workspace. When testing ends, follow [Costs and cleanup](#costs-and-cleanup).
