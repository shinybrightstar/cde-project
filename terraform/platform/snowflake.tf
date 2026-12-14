# Snowflake warehouse layer: database, schemas, compute, roles, service users and the S3 stage.

locals {
  db = var.snowflake_database
}

# ---------------------------------------------------------------- compute (X-Small, suspends after 60s idle)
resource "snowflake_warehouse" "load" {
  name                = "CDEBITE_LOAD_WH"
  warehouse_size      = "XSMALL"
  auto_suspend        = 60
  auto_resume         = true
  initially_suspended = true
  comment             = "COPY INTO from the raw lake"
}

resource "snowflake_warehouse" "transform" {
  name                = "CDEBITE_TRANSFORM_WH"
  warehouse_size      = "XSMALL"
  auto_suspend        = 60
  auto_resume         = true
  initially_suspended = true
  comment             = "dbt transformations"
}

# ---------------------------------------------------------------- storage
resource "snowflake_database" "cdebite" {
  name                        = local.db
  data_retention_time_in_days = 1
  comment                     = "CDEBite unified data platform"
}

resource "snowflake_schema" "raw" {
  database = snowflake_database.cdebite.name
  name     = "RAW"
  comment  = "Raw tables loaded 1:1 from the Parquet lake (all text + ingestion metadata)"
}

resource "snowflake_storage_integration_aws" "lake" {
  name                      = "CDEBITE_LAKE_INTEGRATION"
  enabled                   = true
  storage_provider          = "S3"
  storage_aws_role_arn      = local.snowflake_s3_role_arn
  storage_allowed_locations = ["s3://${var.lake_bucket_name}/raw/"]
  comment                   = "Read access to the CDEBite raw lake via IAM role (no keys stored)"
}

resource "snowflake_stage_external_s3" "lake" {
  database            = snowflake_database.cdebite.name
  schema              = snowflake_schema.raw.name
  name                = "LAKE_STAGE"
  url                 = "s3://${var.lake_bucket_name}/"
  storage_integration = snowflake_storage_integration_aws.lake.name
  comment             = "Root of the raw lake; the loader copies from raw/<source>/<entity>/"
  depends_on          = [aws_iam_role_policy.snowflake_read_lake]
}

# ---------------------------------------------------------------- roles
resource "snowflake_account_role" "loader" {
  name    = "CDEBITE_LOADER"
  comment = "Loads lake files into RAW"
}

resource "snowflake_account_role" "transformer" {
  name    = "CDEBITE_TRANSFORMER"
  comment = "Runs dbt: reads RAW, owns STAGING/INTERMEDIATE/MARTS"
}

resource "snowflake_account_role" "reporter" {
  name    = "CDEBITE_REPORTER"
  comment = "Read-only access to the marts for BI and analysts"
}

# Role hierarchy: custom roles roll up to SYSADMIN so admins can manage their objects.
resource "snowflake_grant_account_role" "to_sysadmin" {
  for_each         = toset([snowflake_account_role.loader.name, snowflake_account_role.transformer.name, snowflake_account_role.reporter.name])
  role_name        = each.value
  parent_role_name = "SYSADMIN"
}

# Loader
resource "snowflake_grant_privileges_to_account_role" "loader_wh" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["USAGE", "OPERATE"]
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = snowflake_warehouse.load.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "loader_db" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.cdebite.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "loader_raw_schema" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["USAGE", "CREATE TABLE"]
  on_schema {
    schema_name = snowflake_schema.raw.fully_qualified_name
  }
}

resource "snowflake_grant_privileges_to_account_role" "loader_stage" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["USAGE"]
  on_schema_object {
    object_type = "STAGE"
    object_name = snowflake_stage_external_s3.lake.fully_qualified_name
  }
}

# Transformer
resource "snowflake_grant_privileges_to_account_role" "transformer_wh" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["USAGE", "OPERATE"]
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = snowflake_warehouse.transform.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "transformer_db" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["USAGE", "CREATE SCHEMA"]
  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.cdebite.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "transformer_raw_usage" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["USAGE"]
  on_schema {
    schema_name = snowflake_schema.raw.fully_qualified_name
  }
}

resource "snowflake_grant_privileges_to_account_role" "transformer_raw_read_existing" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    all {
      object_type_plural = "TABLES"
      in_schema          = snowflake_schema.raw.fully_qualified_name
    }
  }
}

resource "snowflake_grant_privileges_to_account_role" "transformer_raw_read_future" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    future {
      object_type_plural = "TABLES"
      in_schema          = snowflake_schema.raw.fully_qualified_name
    }
  }
}

# Reporter: read the marts dbt creates (future grants cover tables built after this apply).
resource "snowflake_grant_privileges_to_account_role" "reporter_db" {
  account_role_name = snowflake_account_role.reporter.name
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.cdebite.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "reporter_wh" {
  account_role_name = snowflake_account_role.reporter.name
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = snowflake_warehouse.transform.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "reporter_future_schemas" {
  account_role_name = snowflake_account_role.reporter.name
  privileges        = ["USAGE"]
  on_schema {
    future_schemas_in_database = snowflake_database.cdebite.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "reporter_future_tables" {
  account_role_name = snowflake_account_role.reporter.name
  privileges        = ["SELECT"]
  on_schema_object {
    future {
      object_type_plural = "TABLES"
      in_database        = snowflake_database.cdebite.name
    }
  }
}

# ---------------------------------------------------------------- service users (key-pair auth, no passwords)
resource "snowflake_network_policy" "service" {
  count           = length(var.snowflake_allowed_ips) > 0 ? 1 : 0
  name            = "CDEBITE_SERVICE_NETWORK_POLICY"
  allowed_ip_list = var.snowflake_allowed_ips
  comment         = "Restricts CDEBite service users to known egress IPs"
}

resource "snowflake_service_user" "loader" {
  name              = "CDEBITE_LOADER_SVC"
  default_role      = snowflake_account_role.loader.name
  default_warehouse = snowflake_warehouse.load.name
  default_namespace = "${local.db}.RAW"
  rsa_public_key    = var.snowflake_loader_public_key
  network_policy    = length(var.snowflake_allowed_ips) > 0 ? snowflake_network_policy.service[0].name : null
  comment           = "Ingestion pipeline (COPY INTO RAW)"
}

resource "snowflake_service_user" "dbt" {
  name              = "CDEBITE_DBT_SVC"
  default_role      = snowflake_account_role.transformer.name
  default_warehouse = snowflake_warehouse.transform.name
  rsa_public_key    = var.snowflake_dbt_public_key
  network_policy    = length(var.snowflake_allowed_ips) > 0 ? snowflake_network_policy.service[0].name : null
  comment           = "dbt transformations"
}

resource "snowflake_grant_account_role" "loader_user" {
  role_name = snowflake_account_role.loader.name
  user_name = snowflake_service_user.loader.name
}

resource "snowflake_grant_account_role" "dbt_user" {
  role_name = snowflake_account_role.transformer.name
  user_name = snowflake_service_user.dbt.name
}
