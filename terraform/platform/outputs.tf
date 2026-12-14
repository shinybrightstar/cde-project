output "lake_bucket" {
  value = aws_s3_bucket.lake.bucket
}

output "lake_uri" {
  description = "Set LAKE_URI to this value"
  value       = "s3://${aws_s3_bucket.lake.bucket}"
}

output "pipeline_role_arn" {
  description = "Role the pipeline assumes (role_arn in an AWS CLI profile)"
  value       = aws_iam_role.pipeline.arn
}

output "snowflake_stage" {
  description = "Set SNOWFLAKE_STAGE to this value"
  value       = snowflake_stage_external_s3.lake.fully_qualified_name
}

output "snowflake_loader_user" {
  value = snowflake_service_user.loader.name
}

output "snowflake_dbt_user" {
  value = snowflake_service_user.dbt.name
}
