# Terraform needs only the provider schema to read the downloaded lab snapshot.
# There is no remote backend or managed infrastructure in this directory.
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.100.0"
    }
  }
}
