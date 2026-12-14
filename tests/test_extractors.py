import csv
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from cdebite_pipeline.entities import get_entity
from cdebite_pipeline.extractors import make_extractor
from cdebite_pipeline.extractors.gsheets import values_to_table
from cdebite_pipeline.extractors.postgres import parse_text_timestamp
from cdebite_pipeline.extractors.s3_parquet import partition_values
from cdebite_pipeline.loaders.snowflake_loader import copy_file_names


def _write_csv(path: Path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def test_parse_text_timestamp_formats():
    assert parse_text_timestamp("2026-10-01 3:00:00") == datetime(2026, 10, 1, 3)
    assert parse_text_timestamp("2026-10-01T11:00:00+01:00") == datetime(2026, 10, 1, 10)
    assert parse_text_timestamp("2026-10-01T11:00:00Z") == datetime(2026, 10, 1, 11)
    assert parse_text_timestamp("01/10/2026 11:05") == datetime(2026, 10, 1, 11, 5)
    assert parse_text_timestamp("garbage") is None
    assert parse_text_timestamp(None) is None


def test_sample_postgres_watermark_is_incremental(settings):
    path = Path(settings.sample_root) / "supabase" / "orders.csv"
    _write_csv(
        path, ["order_id", "updated_at"], [["a", "2026-10-01 10:00:00"], ["b", "2026-10-02T09:00:00Z"]]
    )
    entity = get_entity("orders")

    first = make_extractor(settings, entity, {})
    rows = sum(c.table.num_rows for c in first.chunks())
    assert rows == 2
    assert first.new_state["watermark"] == "2026-10-02T09:00:00"

    # Next run: only rows at or after the watermark come back.
    _write_csv(
        path,
        ["order_id", "updated_at"],
        [["a", "2026-10-01 10:00:00"], ["b", "2026-10-02T09:00:00Z"], ["c", "2026-10-03 08:00:00"]],
    )
    second = make_extractor(settings, entity, first.new_state)
    ids = [r["order_id"] for c in second.chunks() for r in c.table.to_pylist()]
    assert ids == ["b", "c"]


def test_s3_extractor_reads_only_new_and_late_files(settings):
    root = Path(settings.sample_root) / "s3" / "app_events"

    def write(day, name, ids):
        p = root / f"year=2026/month=10/day={day}" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table({"eventId": ids}), p)

    write("01", "a.parquet", ["e1", "e2"])
    entity = get_entity("app_events")
    first = make_extractor(settings, entity, {})
    chunks = list(first.chunks())
    assert [c.table.column_names for c in chunks] == [["event_id", "year", "month", "day"]]

    # A late file for an EARLIER day plus a new day: both must be picked up, nothing re-read.
    write("02", "b.parquet", ["e3"])
    write("01", "late.parquet", ["e4"])
    second = make_extractor(settings, entity, first.new_state)
    got = sorted(r["event_id"] for c in second.chunks() for r in c.table.to_pylist())
    assert got == ["e3", "e4"]

    third = make_extractor(settings, entity, second.new_state)
    assert list(third.chunks()) == []


def test_partition_values():
    assert partition_values("b/x/year=2026/month=10/day=03/f.parquet") == {
        "year": "2026",
        "month": "10",
        "day": "03",
    }


def test_values_to_table_handles_ragged_and_blank_rows():
    t = values_to_table(
        [["Ticket ID", "Order ID", ""], ["TKT-1", "#ABC"], ["", "", ""], ["TKT-2", "x", "extra"]]
    )
    assert t.column_names == ["ticket_id", "order_id", "column_3"]
    assert t.to_pylist() == [
        {"ticket_id": "TKT-1", "order_id": "#ABC", "column_3": None},
        {"ticket_id": "TKT-2", "order_id": "x", "column_3": "extra"},
    ]


def test_snowflake_copy_file_names_are_stage_relative():
    names = copy_file_names(
        "raw/supabase/orders",
        [
            "raw/supabase/orders/ingest_date=2026-10-01/batch_id=b1/part-00000.parquet",
            "raw/supabase/orders/ingest_date=2026-10-02/batch_id=b2/part-00001.parquet",
        ],
    )
    assert names == (
        "'ingest_date=2026-10-01/batch_id=b1/part-00000.parquet', "
        "'ingest_date=2026-10-02/batch_id=b2/part-00001.parquet'"
    )
