terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    snowflake = {
      source  = "snowflakedb/snowflake"
      version = "~> 2.25"
    }
  }

  # Remote state in S3 (bucket created by ../bootstrap). Values come from backend.hcl:
  #   terraform init -backend-config=backend.hcl
  # use_lockfile gives native S3 state locking (no DynamoDB table needed).
  backend "s3" {
    key          = "cdebite/platform/terraform.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}
