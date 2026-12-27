# Terraform infrastructure

Choose the directory that matches your goal. Each directory has a separate Terraform configuration.

For the two-resource example, [scan locally](../../docs/USAGE.md#6-choose-your-first-scan) with option B or follow the [GitHub Actions lab](../../docs/GITHUB_ACTIONS.md#2-scan-the-live-aws-lab). Both use the same [VPC and security group](../../examples/live-usage/driftctl-example-security-group.tf). The local example stores state in its own directory. The GitHub Actions lab reads state from S3.

## Folders

| Directory | Purpose | Before you use it |
| --- | --- | --- |
| [aws-lab-scan](aws-lab-scan/) | Supplies the AWS provider schema for the [GitHub Actions lab](../../docs/GITHUB_ACTIONS.md#2-scan-the-live-aws-lab). The schema tells Terraform how to read the downloaded state. | The workflow uses AWS provider `5.100.0` and its lock file. This directory defines no resources or remote backend. |
| [example-infrastructure](example-infrastructure/) | Creates a security group in an existing VPC, an encrypted S3 bucket and a separate validation network with IAM resources. | Supply three inputs and review all the `.tf` files. This example changes two networks. |
| [live-validation](live-validation/README.md) | Creates the network, IAM resources and private DNS zone for controlled tests. EC2 and ECS on Fargate are optional. | Read the [cost and cleanup notes](live-validation/README.md#costs-and-cleanup) before planning a deployment. |

> [!WARNING]
> Use a dedicated test account and a separate working directory for each project. Never copy these files into a project that manages existing infrastructure. Terraform can change resources in the selected state.
>
> Keep credentials, local variable files, state, saved plans and scan results out of Git. Keep the tracked `.terraform.lock.hcl` files. They record provider selections and checksums.

## Review the example infrastructure

The [main file](example-infrastructure/main.tf) adds `demo-web-sg` to the VPC you supply. The group permits inbound TCP port 443 from `10.0.0.0/8`. The file also creates a new S3 bucket with AES256 encryption and all four public access blocks enabled.

The [network file](example-infrastructure/validation-networking.tf) always creates a separate `10.30.0.0/16` VPC, two subnets, an internet gateway, a public route and a network ACL. It also creates an EC2 role with the AWS-managed `ReadOnlyAccess` policy and an instance profile. This role serves the example. Use the [dedicated inventory policy](../iam/driftctl-read-only-policy.json) for DriftCTL.

For a plan, open `infra/terraform/example-infrastructure` in a fresh copy of the repository. Create a private `terraform.tfvars` file there. If one exists, review it before editing. Supply the inputs from [variables.tf](example-infrastructure/variables.tf).

| Input | Value to use |
| --- | --- |
| `aws_region` | A Region where the account can use the zones ending in `a` and `b`. |
| `vpc_id` | The ID of an existing test VPC in that Region. The example creates a security group in this VPC. |
| `artifacts_bucket_name` | A unique name for a new bucket. Keep it separate from any Terraform state bucket. |
| `enable_validation_route53` | Leave at `false` to skip the optional public hosted zone and A record. |
| `validation_route53_zone_name` | If you enable DNS, review the zone name. The example defaults to `driftctl-validation.invalid`. |

Review [S3 pricing](https://aws.amazon.com/s3/pricing/) and [Route 53 pricing](https://aws.amazon.com/route53/pricing/). The `Project=DriftCTL-Validation` tag applies to the network examples. A scan with this filter excludes the web security group and bucket because they lack that tag.

To inspect the configuration without creating resources, run these commands one at a time in the example directory.

```shell
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
```

Expect successful initialization and `Success! The configuration is valid.` This [configuration check](https://developer.hashicorp.com/terraform/cli/commands/validate) does not test your AWS permissions, variable values or resource costs.

## Using the live-validation reference

Follow the [live-validation setup](live-validation/README.md#start-safely) to prepare a new lab. It uses Terraform 1.6 or later and AWS provider 5.x. The private hosted zone can incur charges even with both compute options off.

The [validation guide](../../docs/VALIDATION.md#choose-the-tests) maps each test to the resources it needs. The [evidence index](../../docs/screenshots/README.md#load-balancer-database-and-routing-tests) includes earlier tests with a NAT gateway, a load balancer and a database. The current `live-validation` project omits those resources.
