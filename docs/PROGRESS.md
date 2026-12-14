# CDEBite Capstone: Assessment and Progress Tracker

Last updated: 2026-12-11. Submission deadline: **2026-12-23**.

## 1. Project assessment (initial inspection)

### What the upstream brief provides
`coredataengineers/CDE-Capstone-Project-Cohort-3` contains **only a README**: no starter code,
datasets, schemas files or configuration. Everything below must be built from scratch.

| Source | Entities | Access requirement |
|---|---|---|
| Supabase Postgres | users, restaurants, orders, order_items, payments, couriers | Credentials stored in AWS SSM `/production/supabase/database/credentials` (eu-central-1) |
| AWS S3 Parquet | app_events, driver_gps_pings (partitioned year/month/day) | Bucket `cde-capstone-project` (eu-central-1), bootcamp IAM user |
| Google Sheets | 4 operational/commercial trackers (names/columns not in the brief) | Copy to your own private Drive, then read with a GCP service account |

Mandatory deliverables: raw Parquet data lake with load metadata, a data warehouse, dbt models,
Airflow orchestration (idempotency, incremental loads, retries, alerts), a Docker image pushed to
a registry, CI (lint) and CD (build and push) on GitHub Actions, Terraform for all cloud
infrastructure with remote state in object storage, a README with an architecture diagram, and a
management presentation.

### Environment findings (this machine)
| Item | Status |
|---|---|
| Your repo `shinybrightstar/cde-project` | Empty apart from a one-line README; reachable |
| AWS CLI | Installed, **no credentials configured** |
| Docker | Installed, **daemon not running** (start Docker Desktop) |
| Terraform | Installed (v1.17) |
| Python | 3.14 only. dbt-core fails to install on 3.14, so local tooling uses a separate Python 3.12 (via uv), and Airflow runs in Docker on 3.12 |
| dbt / Airflow / gcloud / gh | Not installed locally (dbt goes into a venv; Airflow runs in Docker) |

### Blockers that need you
1. **AWS credentials** for the bootcamp IAM user (region `eu-central-1`). Without them nothing can be read
   from S3 or SSM, so no real data has been extracted yet.
2. **Google Sheets**: copy the 4 sheets to your Drive, create a GCP service account, share the sheets with it,
   and provide the sheet IDs and the key file path. The sheet columns are unknown until then.
3. **Warehouse account**: a Snowflake trial (free, 30 days, covers the deadline).
4. **Docker Hub** account and access token, stored as GitHub Actions secrets.
5. **Terraform permissions**: the bootcamp user is described as having S3 and SSM permissions only.
   Creating IAM users or roles is probably not allowed, so `terraform apply` may need your own AWS account.

### Key technical decisions
- **Warehouse: Snowflake.** It has a free trial, a good dbt adapter and a Terraform provider. It loads Parquet
  directly from S3 through an external stage and runs independently of the bootcamp AWS account's limited permissions.
  Redshift Serverless was rejected: it costs about $3 an hour while running and needs IAM and VPC rights the
  bootcamp user probably lacks. The dbt SQL uses cross-database macros, and the test suite runs on DuckDB,
  so the models can be checked locally without any cloud account.
- **Lake layout:** `s3://<lake-bucket>/raw/<source>/<entity>/ingest_date=YYYY-MM-DD/<run_id>.parquet`, plus
  `_ingested_at`, `_source_system`, `_source_object` and `_batch_id` columns.
- **Incremental logic:** watermark on `updated_at` (Postgres), processed-partition manifest (S3),
  full snapshot (static Sheets); deduplication and late-data handling happen in dbt.

## 2. Progress tracker

Legend: Done-tested / Done-untested / Blocked / Todo

| # | Component | Status | Notes |
|---|---|---|---|
| 1 | Repo scaffold, .gitignore, .env.example | Todo | |
| 2 | Python ingestion package | Todo | |
| 3 | Unit tests for ingestion | Todo | |
| 4 | dbt project (staging, intermediate, marts, tests) | Todo | |
| 5 | Airflow DAGs | Todo | |
| 6 | Docker / compose | Todo | |
| 7 | Terraform (AWS + Snowflake, S3 backend) | Todo | |
| 8 | GitHub Actions CI/CD | Todo | |
| 9 | README + architecture diagram | Todo | |
| 10 | Handover document | Todo | |
| 11 | Management presentation | Todo | |
| 12 | Real data extraction and end-to-end run | Blocked | Needs credentials (see above) |
