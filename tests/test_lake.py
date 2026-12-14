from datetime import date

import pyarrow as pa

from cdebite_pipeline.entities import get_entity
from cdebite_pipeline.lake import Lake


def test_write_batch_replaces_previous_attempt(tmp_path):
    lake = Lake(str(tmp_path))
    entity = get_entity("orders")
    lake.write_batch([pa.table({"a": ["1", "2", "3"]})], entity, date(2026, 10, 1), "b1")
    files, rows = lake.write_batch([pa.table({"a": ["1"]})], entity, date(2026, 10, 1), "b1")
    assert rows == 1
    assert lake.list_files(entity) == files
    assert files[0].endswith("raw/supabase/orders/ingest_date=2026-10-01/batch_id=b1/part-00000.parquet")


def test_empty_batch_writes_nothing(tmp_path):
    lake = Lake(str(tmp_path))
    entity = get_entity("orders")
    files, rows = lake.write_batch(
        [pa.table({"a": pa.array([], pa.string())})], entity, date(2026, 10, 1), "b1"
    )
    assert (files, rows) == ([], 0)
    assert lake.list_files(entity) == []


def test_state_round_trip(tmp_path):
    lake = Lake(str(tmp_path))
    entity = get_entity("users")
    assert lake.read_state(entity) == {}
    lake.write_state(entity, {"watermark": "2026-10-01T00:00:00"})
    assert lake.read_state(entity) == {"watermark": "2026-10-01T00:00:00"}
