"""CDEBite daily pipeline.

    extract (per entity) -> load to warehouse RAW -> dbt source tests -> dbt build (models + tests)
                                                                     -> source freshness (warn only)

Best practices implemented here:
* Idempotency: the batch id comes from the DAG run, so a retried task overwrites its own
  lake folder. Loaders skip files already in the warehouse, and dbt models are rebuilt or merged on keys.
* Incremental processing: Postgres watermarks, the S3 object manifest and incremental dbt models.
* Retries with exponential backoff, task timeouts, one active run at a time.
* Failure alerts through Slack (SLACK_WEBHOOK_URL), plus Airflow's own task logs.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task, task_group

from cdebite_pipeline.entities import Source, entities_for

DBT_DIR = os.environ.get("DBT_PROJECT_DIR", "/opt/airflow/dbt/cdebite")
# DuckDB allows one writer at a time, so local runs serialise loads through a 1-slot pool.
# Snowflake handles concurrent COPY statements, so the default pool is used there.
LOAD_POOL = "duckdb_writer" if os.environ.get("WAREHOUSE", "duckdb") == "duckdb" else "default_pool"
DBT = f"cd {DBT_DIR} && dbt --no-use-colors"


def alert_on_failure(context) -> None:
    from cdebite_pipeline.alerts import send_alert

    ti = context["task_instance"]
    send_alert(
        title=f"CDEBite pipeline failed: {ti.dag_id}.{ti.task_id}",
        details=(
            f"Run: {context.get('run_id')}\nTry: {ti.try_number}\n"
            f"Error: {str(context.get('exception'))[:500]}"
        ),
    )


def batch_id_from_run(run_id: str) -> str:
    """'scheduled__2026-12-11T03:00:00+00:00' -> 'scheduled__2026-12-11T03_00_00_00_00' (safe in S3 keys)."""
    return re.sub(r"[^A-Za-z0-9_\-T]", "_", run_id)


default_args = {
    "owner": "data-engineering",
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=20),
    "execution_timeout": timedelta(hours=1),
    "on_failure_callback": alert_on_failure,
}


@dag(
    dag_id="cdebite_daily_pipeline",
    description="Supabase + S3 + Google Sheets -> Parquet lake -> warehouse -> dbt marts",
    schedule="0 3 * * *",
    start_date=datetime(2026, 10, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["cdebite", "ingestion", "dbt"],
    doc_md=__doc__,
)
def cdebite_daily_pipeline():
    @task(task_id="extract")
    def extract(entity_name: str, **context) -> dict:
        from cdebite_pipeline.pipeline import extract_entity

        logical_date = context["logical_date"] or context["dag_run"].run_after
        return extract_entity(
            entity_name,
            batch_id=batch_id_from_run(context["run_id"]),
            ingest_date=logical_date.date(),
        )

    @task(task_id="load", pool=LOAD_POOL)
    def load(entity_name: str, extract_summary: dict) -> dict:
        from cdebite_pipeline.pipeline import load_entity

        return load_entity(entity_name)

    loads = []
    for source in Source:

        @task_group(group_id=f"ingest_{source.value}")
        def ingest(source=source):
            for entity in entities_for(source):

                @task_group(group_id=entity.name)
                def one(entity_name=entity.name):
                    return load(entity_name, extract(entity_name))

                one()

        loads.append(ingest())

    source_tests = BashOperator(
        task_id="dbt_test_sources",
        pool=LOAD_POOL,
        bash_command=f"{DBT} test --select 'source:*'",
        append_env=True,
        retries=0,
    )
    dbt_build = BashOperator(
        task_id="dbt_build",
        pool=LOAD_POOL,
        bash_command=f"{DBT} build --exclude 'source:*'",
        append_env=True,
        retries=1,
    )
    freshness = BashOperator(
        task_id="dbt_source_freshness",
        pool=LOAD_POOL,
        bash_command=f"{DBT} source freshness || echo 'freshness warnings only'",
        append_env=True,
        retries=0,
    )

    @task(task_id="report_success", trigger_rule="all_success")
    def report_success(**context) -> None:
        from cdebite_pipeline.log import get_logger

        get_logger("cdebite.dag").info("CDEBite run %s completed", context["run_id"])

    loads >> source_tests >> dbt_build >> [freshness, report_success()]


cdebite_daily_pipeline()
