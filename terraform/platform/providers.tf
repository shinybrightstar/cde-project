provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = "cdebite"
      ManagedBy   = "terraform"
      Environment = var.environment
    }
  }
}

# Snowflake credentials come from environment variables, never from code:
#   SNOWFLAKE_ORGANIZATION_NAME, SNOWFLAKE_ACCOUNT_NAME, SNOWFLAKE_USER,
#   SNOWFLAKE_AUTHENTICATOR=SNOWFLAKE_JWT, SNOWFLAKE_PRIVATE_KEY (or SNOWFLAKE_PASSWORD)
# The Terraform user needs ACCOUNTADMIN (or SYSADMIN + SECURITYADMIN) for the storage integration.
provider "snowflake" {
  role = var.snowflake_admin_role
}

data "aws_caller_identity" "current" {}
