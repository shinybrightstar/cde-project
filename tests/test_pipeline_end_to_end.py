"""Runs the real generator -> extract -> lake -> DuckDB load path on a small synthetic dataset."""

import duckdb
from generate_sample_data import generate

from cdebite_pipeline.entities import ENTITIES
from cdebite_pipeline.pipeline import extract_entity, load_entity


def test_full_extract_and_load_is_idempotent(settings):
    counts = generate(__import__("pathlib").Path(settings.sample_root), seed=7)

    for name in ENTITIES:
        extract_entity(name, "batch1", settings=settings)
        load_entity(name, settings=settings)

    con = duckdb.connect(settings.duckdb_path, read_only=True)
    loaded = {
        name: con.execute(f'select count(*) from raw."{e.raw_table}"').fetchone()[0]
        for name, e in ENTITIES.items()
    }
    con.close()
    assert loaded == counts | {k: loaded[k] for k in loaded if k not in counts}
    assert loaded["orders"] == counts["orders"]

    # Re-loading without new lake files must not add rows.
    for name in ENTITIES:
        assert load_entity(name, settings=settings)["rows_loaded"] == 0

    # Metadata columns are present.
    con = duckdb.connect(settings.duckdb_path, read_only=True)
    cols = {r[0] for r in con.execute("describe raw.supabase__orders").fetchall()}
    con.close()
    assert {"_batch_id", "_ingested_at", "_source_system", "_source_object", "_lake_file"} <= cols
