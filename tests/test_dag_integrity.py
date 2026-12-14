"""DAG import and structure checks. Skipped when Airflow is not installed (it runs in the Docker CI job)."""

import os

import pytest

pytest.importorskip("airflow")

from airflow.dag_processing.dagbag import DagBag


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder=os.environ.get("CDEBITE_DAGS_FOLDER", "airflow/dags"))


def test_no_import_errors(dagbag):
    assert dagbag.import_errors == {}


def test_pipeline_structure(dagbag):
    dag = dagbag.dags.get("cdebite_daily_pipeline")
    assert dag is not None
    ids = set(dag.task_ids)
    # 12 entities x (extract + load) + 3 dbt tasks + success report
    assert len(ids) == 12 * 2 + 4
    assert "ingest_supabase.orders.extract" in ids
    assert "ingest_s3_events.app_events.load" in ids
    build = dag.get_task("dbt_build")
    assert dag.get_task("dbt_test_sources").task_id in build.upstream_task_ids
    # every load must finish before dbt starts
    loads = {t for t in ids if t.endswith(".load")}
    assert loads == dag.get_task("dbt_test_sources").upstream_task_ids


def test_retries_and_alerts(dagbag):
    dag = dagbag.dags.get("cdebite_daily_pipeline")
    for task in dag.tasks:
        assert task.on_failure_callback, task.task_id
    assert dag.get_task("ingest_supabase.orders.extract").retries == 3
    assert dag.max_active_runs == 1 and dag.catchup is False


def test_batch_id_is_s3_safe():
    from cdebite_pipeline_dag import batch_id_from_run

    assert batch_id_from_run("scheduled__2026-12-11T03:00:00+00:00") == "scheduled__2026-12-11T03_00_00_00_00"
