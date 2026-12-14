# CDEBite Capstone Data Platform

CDEBite is a production-style, multi-source data platform for an on-demand food delivery
business operating across Lisbon, Porto, Braga, and Coimbra.

This repository implements the extraction, raw Parquet lake, warehouse loading, dbt
transformations, orchestration, containerization, infrastructure, CI/CD, and management
reporting deliverables described in the
[CDE cohort capstone brief](https://github.com/coredataengineers/CDE-Capstone-Project-Cohort-3).

## Architecture

```mermaid
flowchart LR
    PG[(Supabase PostgreSQL)]
    S3S[(AWS S3 Parquet)]
    GS[(Four Google Sheets)]

    PG --> EX[Python extraction package]
    S3S --> EX
    GS --> EX

    EX --> LAKE[(Raw S3 or local Parquet lake)]
    LAKE --> DUCK[DuckDB local/CI]
    LAKE --> SF[(Snowflake RAW)]

    DUCK --> DBT[dbt models and tests]
    SF --> DBT

    DBT --> CORE[Staging and intermediate models]
    CORE --> MARTS[Finance, operations, marketing marts]
    MARTS --> REPORT[BI and management reporting]

    AF[Airflow 3] -. orchestrates .-> EX
    AF -. runs .-> DBT
    SLACK[Slack alerts] <-. failures .-> AF

    TF[Terraform] --> LAKE
    TF --> SF
    GHA[GitHub Actions] --> DOCKER[Docker image registry]
    GHA --> TF
```

## Data sources

| Source | Entities | Incremental strategy |
|---|---|---|
| Supabase PostgreSQL | users, restaurants, orders, order_items, payments, couriers | `updated_at`/`created_at` watermark plus overlap |
| AWS S3 | app_events, driver_gps_pings | Processed-object manifest, including late partitions |
| Google Sheets | courier shifts, promotions, restaurant contracts, support tickets | Full snapshot per run |

## Technology choices

- **Python 3.12:** source extraction and normalization
- **Parquet/S3:** immutable raw lake
- **Snowflake:** cloud warehouse
- **DuckDB:** local development and CI warehouse
- **dbt:** staging, intermediate, fact/dimension, reporting models, and tests
- **Airflow 3:** daily orchestration, retries, task pooling, and failure alerts
- **Docker/Compose:** reproducible pipeline and local orchestration
- **Terraform:** AWS lake/IAM and Snowflake infrastructure
- **GitHub Actions:** lint, tests, dbt build, Docker validation, and image publishing

## Project structure

```text
src/cdebite_pipeline/       Extraction, normalization, lake, loaders, and CLI
scripts/                    Synthetic source-data generator
airflow/dags/               Daily orchestration DAG
dbt/cdebite/                dbt project and data tests
tests/                      Unit, integration, and end-to-end tests
terraform/bootstrap/         Terraform state-bucket bootstrap
terraform/platform/         AWS and Snowflake platform infrastructure
.github/workflows/          CI and container CD
docker/                     Pipeline/DAG container image
docs/                       Progress and handover documentation
data/sample_sources/        Synthetic data for credential-free runs
```

## Quick start

Python 3.11 or newer is required. Python 3.12 is recommended.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
make install
make e2e
make test
make lint
```

The sample pipeline uses synthetic source data, a local Parquet lake, and a local DuckDB
warehouse. It does not require AWS, Google, or Snowflake credentials.

## Running individual stages

```bash
# Synthetic source data
make sample

# Extract every source and load RAW tables
make pipeline

# Build staging, intermediate, and mart models and run dbt tests
make dbt

# Full sample end-to-end run
make e2e

# Start the local Airflow stack
cp .env.example .env
# Edit .env before starting
make up
```

Airflow is available at `http://localhost:8080`.

## Live environment setup

Copy [.env.example](.env.example) to `.env` and configure credentials as secrets.
Never commit `.env`, private keys, service-account files, or tokens.

Required source settings:

- `SOURCE_MODE=live`
- `AWS_REGION=eu-central-1`
- `SUPABASE_SSM_PARAMETER=/production/supabase/database/credentials`
- `EVENTS_SOURCE_URI=s3://cde-capstone-project`
- `GOOGLE_SERVICE_ACCOUNT_FILE` and the four `GSHEET_ID_*` values
- `LAKE_URI=s3://<lake-bucket>`

Snowflake settings:

- `WAREHOUSE=snowflake`
- `DBT_TARGET=prod`
- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_TRANSFORM_USER`
- `SNOWFLAKE_TRANSFORM_ROLE`
- `SNOWFLAKE_TRANSFORM_WAREHOUSE`
- `SNOWFLAKE_PRIVATE_KEY_PATH`

AWS credentials should come from an AWS profile or assumed role. The pipeline should not
use long-lived access keys in the deployed environment.

## Warehouse and dbt model layers

- **RAW:** source-shaped tables containing ingestion metadata
- **STAGING:** standardized names, types, and identifiers
- **INTERMEDIATE:** enriched orders, deliveries, shift payments, and customer history
- **CORE:** dimensions and facts for customers, restaurants, couriers, orders, payments,
  and deliveries
- **REPORTING:** daily profitability, funnel, promotion, courier, restaurant, and delivery
  performance reports

Core data tests include order reconciliation, margin reconciliation, order timeline
ordering, and refund limits.

## Infrastructure

Bootstrap and apply the Terraform platform separately:

```bash
cd terraform/bootstrap
terraform init
terraform apply -var="state_bucket_name=<globally-unique-name>"

cd ../platform
cp terraform.tfvars.example terraform.tfvars
terraform init -backend-config=backend.hcl
terraform plan
terraform apply
```

The bootstrap bucket holds Terraform state for the platform. Platform infrastructure
includes the raw lake bucket, IAM roles/policies, Snowflake databases/schemas, roles,
service users, warehouses, and the external storage stage.

## CI/CD

The CI workflow:

- lints Python and SQL
- runs unit and end-to-end tests
- runs dbt build and tests
- validates Terraform
- builds the Docker image and tests the DAG

The CD workflow publishes the pipeline image to Docker Hub after successful CI or for
version tags. Configure `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` as GitHub secrets.

## Operational behavior

- Retries use exponential backoff and task execution limits.
- Batch IDs make extraction writes repeatable.
- Postgres uses lookback watermarks.
- S3 uses a processed-object manifest, including late-arriving partitions.
- Google Sheets are loaded as snapshots.
- DuckDB loads are serialized through an Airflow pool.
- Snowflake loader files are tracked in RAW using `_lake_file`.
- Failures can send details to Slack through `SLACK_WEBHOOK_URL`.

## Submission evidence

See [PROGRESS.md](docs/PROGRESS.md) for implementation status, blockers, and verification.
See [HANDOVER.md](docs/HANDOVER.md) for credentials, deployment, and operations guidance.
See [MANAGEMENT_PRESENTATION.md](docs/MANAGEMENT_PRESENTATION.md) for the management-ready
project summary and [CDEBite_Management_Presentation.pptx](docs/CDEBite_Management_Presentation.pptx)
for the downloadable slide deck.

## Known limitations

- Live credentials are intentionally not stored in this repository.
- Live AWS, Google Sheets, and Snowflake runs require accounts and external access.
- The synthetic dataset validates mechanics and may not represent the statistical quality
  of production data.
- Source freshness is warning-only until real operating expectations are confirmed.