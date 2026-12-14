"""Orchestration-agnostic pipeline steps, called by both the CLI and the Airflow DAG."""

from __future__ import annotations

from datetime import UTC, date, datetime

from cdebite_pipeline.config import Settings
from cdebite_pipeline.entities import get_entity
from cdebite_pipeline.extractors import make_extractor
from cdebite_pipeline.lake import Lake
from cdebite_pipeline.loaders import make_loader
from cdebite_pipeline.log import get_logger
from cdebite_pipeline.normalize import add_metadata

log = get_logger(__name__)


def extract_entity(
    entity_name: str,
    batch_id: str,
    ingest_date: date | None = None,
    settings: Settings | None = None,
) -> dict:
    """Extract one entity from its source into the raw lake, then save its incremental state.

    State is written only after the Parquet files are written. If the task fails
    midway, the next attempt re-reads the same data and overwrites the same batch
    folder, so a retry never duplicates or skips data.
    """
    settings = settings or Settings.from_env()
    entity = get_entity(entity_name)
    ingest_date = ingest_date or datetime.now(UTC).date()
    ingested_at = datetime.now(UTC)
    lake = Lake(settings.lake_uri, settings.aws_region)
    extractor = make_extractor(settings, entity, lake.read_state(entity))

    tables = (
        add_metadata(
            chunk.table,
            batch_id=batch_id,
            ingested_at=ingested_at,
            source_system=entity.source.value,
            source_object=chunk.source_object,
        )
        for chunk in extractor.chunks()
    )
    files, rows = lake.write_batch(tables, entity, ingest_date, batch_id)

    state = dict(extractor.new_state)
    state.update(
        last_batch_id=batch_id,
        last_run_at=ingested_at.isoformat(),
        last_row_count=rows,
    )
    lake.write_state(entity, state)
    summary = {"entity": entity.name, "batch_id": batch_id, "rows": rows, "files": len(files)}
    log.info("Extract summary: %s", summary)
    return summary


def load_entity(entity_name: str, settings: Settings | None = None) -> dict:
    """Load any lake files for this entity that are not yet in the warehouse RAW schema."""
    settings = settings or Settings.from_env()
    return make_loader(settings).load_entity(get_entity(entity_name))
