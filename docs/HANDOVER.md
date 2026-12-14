# CDEBite Operational Handover

## Deployment inputs

Create a private `.env` from `.env.example`. Never commit credentials.

### AWS

- Region: `eu-central-1`
- Supabase secret parameter: `/production/supabase/database/credentials`
- Source bucket: `cde-capstone-project`
- Raw lake: output of `terraform/platform` as `lake_uri`
- Authentication: AWS profile or assumed pipeline role

The pipeline IAM role grants read access to source S3 and SSM, and read/write access
to the raw lake. Prefer AWS IAM role assumption instead of access keys.

### Google Sheets

1. Copy the four supplied sheets into a private Google Drive.
2. Create a Google Cloud service account.
3. Share each private sheet with the service account email.
4. Store the JSON key outside git and set `GOOGLE_SERVICE_ACCOUNT_FILE`.
5. Set `GSHEET_ID_*` for the four sheets.

Optional `GSHEET_TAB_*` variables select a named tab. By default, the first tab is used.

### Snowflake

Terraform creates:

- `CDEBITE` database
- RAW, STAGING, INTERMEDIATE, and MARTS schemas
- loader and dbt service users
- loader and transform warehouses
- loader, transformer, and reporter roles
- external stage for the raw lake

Generate separate RSA key pairs for the loader and dbt users. Store private keys outside
git and set the matching public-key PEM bodies in Terraform variables.

### Docker Hub

Configure these GitHub repository secrets:

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`

The CD workflow publishes SHA and semantic-version tags.

### Slack

Set `SLACK_WEBHOOK_URL` to enable task-failure notifications. The Airflow callback sends
DAG, task, try number, and a short error excerpt.

## Local operations

```bash
make install
make e2e
make test
make lint
make up
make down
make clean
```

Do not run `make clean` if local data or warehouse artifacts are needed for presentation.

## Terraform operations

```bash
cd terraform/bootstrap
terraform init
terraform apply -var="state_bucket_name=<unique-state-bucket>"

cd ../platform
terraform init -backend-config=backend.hcl
terraform plan
terraform apply
```

Use a remote backend, plan before apply, and retain Terraform state access in an approved
location. Never place credentials in `terraform.tfvars`.

## Airflow operations

- Schedule: `03:00` UTC daily
- Catchup: disabled
- Maximum concurrent run: one
- Retries: three, with exponential backoff
- Execution timeout: one hour per task
- DuckDB writes: serialized through `duckdb_writer`

Pause or disable the DAG before maintenance. For a live rerun, retry only failed tasks;
batch IDs and loaders are designed to avoid duplicate files and warehouse rows.

## Monitoring checklist

Daily checks:

1. Verify one extraction run exists for each source.
2. Confirm raw lake row counts are stable and plausible.
3. Confirm Snowflake RAW load results contain no aborts.
4. Run dbt source tests and model builds.
5. Investigate freshness warnings for stale sources.
6. Check reconciliation failures before publishing reports.
7. Confirm Slack alerts point to the correct run.

## Incident recovery

- **Postgres extraction failure:** retry after restoring SSM and network access. Watermarks
  overlap existing data and dbt deduplicates keys.
- **S3 extraction failure:** rerun the object manifest task. New and changed signatures are
  reprocessed while unchanged objects are skipped.
- **Sheet extraction failure:** verify sharing, key format, tab names, and sheet IDs.
- **Warehouse load failure:** rerun load tasks. `_lake_file` prevents already-loaded files
  from being copied again.
- **dbt failure:** inspect the failing model/test in dbt logs and rerun downstream build
  after the source issue is fixed.
- **Airflow startup failure:** verify `.env`, PostgreSQL health, and Docker volume access.
