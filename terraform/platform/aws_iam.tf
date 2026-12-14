# Least-privilege IAM for (1) the ingestion pipeline and (2) Snowflake reading the lake.

locals {
  account_id                = data.aws_caller_identity.current.account_id
  snowflake_s3_role_name    = "cdebite-snowflake-lake-reader"
  snowflake_s3_role_arn     = "arn:aws:iam::${local.account_id}:role/${local.snowflake_s3_role_name}"
  pipeline_trust_principals = length(var.pipeline_trusted_principal_arns) > 0 ? var.pipeline_trusted_principal_arns : ["arn:aws:iam::${local.account_id}:root"]
}

# ---------------------------------------------------------------- pipeline
data "aws_iam_policy_document" "pipeline" {
  statement {
    sid       = "ReadSourceEvents"
    actions   = ["s3:GetObject", "s3:ListBucket"]
    resources = ["arn:aws:s3:::${var.source_bucket_name}", "arn:aws:s3:::${var.source_bucket_name}/*"]
  }
  statement {
    sid       = "ReadWriteLake"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"]
    resources = [aws_s3_bucket.lake.arn, "${aws_s3_bucket.lake.arn}/*"]
  }
  statement {
    sid       = "ReadSupabaseSecret"
    actions   = ["ssm:GetParameter"]
    resources = ["arn:aws:ssm:${var.aws_region}:${local.account_id}:parameter${var.supabase_ssm_parameter}"]
  }
  statement {
    sid       = "DecryptSecureStringWithDefaultKey"
    actions   = ["kms:Decrypt"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["ssm.${var.aws_region}.amazonaws.com"]
    }
  }
}

resource "aws_iam_policy" "pipeline" {
  name        = "cdebite-pipeline-access"
  description = "CDEBite ingestion: read source events and Supabase secret, read/write the raw lake"
  policy      = data.aws_iam_policy_document.pipeline.json
}

data "aws_iam_policy_document" "pipeline_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = local.pipeline_trust_principals
    }
  }
}

# The pipeline assumes this role (AWS profile with role_arn), so no long-lived keys are created by Terraform.
resource "aws_iam_role" "pipeline" {
  name                 = "cdebite-pipeline"
  assume_role_policy   = data.aws_iam_policy_document.pipeline_trust.json
  max_session_duration = 14400
}

resource "aws_iam_role_policy_attachment" "pipeline" {
  role       = aws_iam_role.pipeline.name
  policy_arn = aws_iam_policy.pipeline.arn
}

# ---------------------------------------------------------------- Snowflake storage integration role
data "aws_iam_policy_document" "snowflake_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = [snowflake_storage_integration_aws.lake.describe_output[0].iam_user_arn]
    }
    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = [snowflake_storage_integration_aws.lake.describe_output[0].external_id]
    }
  }
}

resource "aws_iam_role" "snowflake_lake_reader" {
  name               = local.snowflake_s3_role_name
  assume_role_policy = data.aws_iam_policy_document.snowflake_trust.json
}

data "aws_iam_policy_document" "snowflake_read_lake" {
  statement {
    actions   = ["s3:GetObject", "s3:GetObjectVersion"]
    resources = ["${aws_s3_bucket.lake.arn}/raw/*"]
  }
  statement {
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = [aws_s3_bucket.lake.arn]
  }
}

resource "aws_iam_role_policy" "snowflake_read_lake" {
  name   = "read-raw-lake"
  role   = aws_iam_role.snowflake_lake_reader.id
  policy = data.aws_iam_policy_document.snowflake_read_lake.json
}
