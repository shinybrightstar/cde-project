"""Environment-driven configuration.

Every setting comes from an environment variable so the same code runs locally,
inside Docker/Airflow and in CI. Secrets are never read from here directly:
database credentials are resolved at runtime from AWS SSM (see ``secrets.py``),
and file-based credentials are referenced by path only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    return int(raw) if raw is not None else default


@dataclass(frozen=True)
class Settings:
    # "live" reads the real Supabase / S3 / Google Sheets sources.
    # "sample" reads synthetic files produced by scripts/generate_sample_data.py.
    source_mode: str = "sample"

    # Raw data lake root: s3://bucket/prefix in the cloud, or a local folder.
    lake_uri: str = "data/lake"
    aws_region: str = "eu-central-1"

    # Supabase / Postgres
    supabase_ssm_parameter: str = "/production/supabase/database/credentials"
    pg_schema: str = "public"
    pg_fetch_size: int = 50_000
    pg_lookback_minutes: int = 60

    # S3 event / telemetry source (bucket root; entity prefixes live in entities.py)
    events_source_uri: str = "s3://cde-capstone-project"

    # Google Sheets
    google_service_account_file: str | None = None
    sheet_ids: dict[str, str] = field(default_factory=dict)

    # Local sample sources (only used when source_mode == "sample")
    sample_root: str = "data/sample_sources"

    # Warehouse: "duckdb" for local/CI, "snowflake" for the cloud deployment
    warehouse: str = "duckdb"
    duckdb_path: str = "data/warehouse/cdebite.duckdb"
    snowflake_account: str | None = None
    snowflake_user: str | None = None
    snowflake_role: str = "CDEBITE_LOADER"
    snowflake_warehouse: str = "CDEBITE_LOAD_WH"
    snowflake_database: str = "CDEBITE"
    snowflake_raw_schema: str = "RAW"
    snowflake_stage: str = "CDEBITE.RAW.LAKE_STAGE"
    snowflake_private_key_path: str | None = None
    snowflake_password: str | None = None

    # Alerting
    slack_webhook_url: str | None = None

    @property
    def lake_is_s3(self) -> bool:
        return self.lake_uri.startswith("s3://")

    @classmethod
    def from_env(cls) -> Settings:
        sheet_ids = {
            name: value
            for name in (
                "courier_shifts_incentives",
                "marketing_campaigns_promos",
                "restaurant_commission_contracts",
                "support_refunds_disputes",
            )
            if (value := _env(f"GSHEET_ID_{name.upper()}"))
        }
        lake_uri = _env("LAKE_URI", "data/lake")
        if not lake_uri.startswith("s3://"):
            lake_uri = str(Path(lake_uri).expanduser().resolve())
        sample_root = str(Path(_env("SAMPLE_ROOT", "data/sample_sources")).expanduser().resolve())
        return cls(
            source_mode=_env("SOURCE_MODE", "sample"),
            lake_uri=lake_uri,
            aws_region=_env("AWS_REGION", _env("AWS_DEFAULT_REGION", "eu-central-1")),
            supabase_ssm_parameter=_env(
                "SUPABASE_SSM_PARAMETER", "/production/supabase/database/credentials"
            ),
            pg_schema=_env("PG_SCHEMA", "public"),
            pg_fetch_size=_env_int("PG_FETCH_SIZE", 50_000),
            pg_lookback_minutes=_env_int("PG_LOOKBACK_MINUTES", 60),
            events_source_uri=_env("EVENTS_SOURCE_URI", "s3://cde-capstone-project"),
            google_service_account_file=_env("GOOGLE_SERVICE_ACCOUNT_FILE"),
            sheet_ids=sheet_ids,
            sample_root=sample_root,
            warehouse=_env("WAREHOUSE", "duckdb"),
            duckdb_path=_env("DUCKDB_PATH", "data/warehouse/cdebite.duckdb"),
            snowflake_account=_env("SNOWFLAKE_ACCOUNT"),
            snowflake_user=_env("SNOWFLAKE_LOADER_USER"),
            snowflake_role=_env("SNOWFLAKE_LOADER_ROLE", "CDEBITE_LOADER"),
            snowflake_warehouse=_env("SNOWFLAKE_LOAD_WAREHOUSE", "CDEBITE_LOAD_WH"),
            snowflake_database=_env("SNOWFLAKE_DATABASE", "CDEBITE"),
            snowflake_raw_schema=_env("SNOWFLAKE_RAW_SCHEMA", "RAW"),
            snowflake_stage=_env("SNOWFLAKE_STAGE", "CDEBITE.RAW.LAKE_STAGE"),
            snowflake_private_key_path=_env("SNOWFLAKE_PRIVATE_KEY_PATH"),
            snowflake_password=_env("SNOWFLAKE_PASSWORD"),
            slack_webhook_url=_env("SLACK_WEBHOOK_URL"),
        )
