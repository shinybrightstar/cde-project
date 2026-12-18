variable "aws_region" {
  type    = string
  default = "eu-central-1"
}

variable "environment" {
  type    = string
  default = "prod"
}

variable "lake_bucket_name" {
  type        = string
  description = "Globally unique name for the raw data lake bucket."
}

variable "source_bucket_name" {
  type        = string
  default     = "cde-capstone-project"
  description = "Existing bootcamp bucket with the app_events and driver_gps_pings Parquet partitions (read-only)."
}

variable "supabase_ssm_parameter" {
  type    = string
  default = "/production/supabase/database/credentials"
}

variable "lake_ia_transition_days" {
  type        = number
  default     = 90
  description = "Days after which raw lake objects move to S3 Standard-IA."
}

# ---------------------------------------------------------------- Snowflake
variable "snowflake_admin_role" {
  type    = string
  default = "ACCOUNTADMIN"
}

variable "snowflake_database" {
  type    = string
  default = "CDEBITE"
}

variable "snowflake_loader_public_key" {
  type        = string
  description = "RSA public key (PEM body, no header/footer) for the loader service user."
  sensitive   = true
}

variable "snowflake_dbt_public_key" {
  type        = string
  description = "RSA public key (PEM body, no header/footer) for the dbt service user."
  sensitive   = true
}

variable "snowflake_allowed_ips" {
  type        = list(string)
  default     = []
  description = "If set, service users may only connect from these CIDRs (network policy)."
}
variable "snowflake_stage_aws_key_id" {
  type        = string
  description = "AWS access key ID Snowflake uses to read the lake (plan B: no IAM role allowed)."
  sensitive   = true
}

variable "snowflake_stage_aws_secret_key" {
  type        = string
  description = "AWS secret access key Snowflake uses to read the lake (plan B: no IAM role allowed)."
  sensitive   = true
}