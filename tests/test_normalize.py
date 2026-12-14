from datetime import UTC, datetime

import pyarrow as pa
import pytest

from cdebite_pipeline.normalize import (
    add_metadata,
    normalize_column_names,
    to_raw_table,
    to_snake_case,
    unify_schemas,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Order ID", "order_id"),
        ("placedAt", "placed_at"),
        (" Promo-Code ", "promo_code"),
        ("UserID", "user_id"),
        ("already_snake", "already_snake"),
        ("2fa_enabled", "c_2fa_enabled"),
        ("   ", "unnamed"),
    ],
)
def test_to_snake_case(raw, expected):
    assert to_snake_case(raw) == expected


def test_duplicate_names_after_normalisation_get_suffix():
    assert normalize_column_names(["user_id", "User ID", "userId"]) == ["user_id", "user_id_2", "user_id_3"]


def test_to_raw_table_stringifies_everything_losslessly():
    table = pa.table(
        {
            "Amount": pa.array([12.5, None]),
            "isActive": pa.array([True, False]),
            "placedAt": pa.array([datetime(2026, 10, 1, 3, 0), None], pa.timestamp("us")),
            "props": pa.array([{"screen": "cart", "n": 2}, None]),
        }
    )
    out = to_raw_table(table)
    assert out.column_names == ["amount", "is_active", "placed_at", "props"]
    assert all(pa.types.is_string(f.type) for f in out.schema)
    rows = out.to_pylist()
    assert rows[0] == {
        "amount": "12.5",
        "is_active": "true",
        "placed_at": "2026-10-01T03:00:00",
        "props": '{"n": 2, "screen": "cart"}',
    }
    assert rows[1]["amount"] is None and rows[1]["props"] is None


def test_add_metadata_appends_columns():
    t = pa.table({"a": ["1", "2"]})
    out = add_metadata(
        t,
        batch_id="b1",
        ingested_at=datetime(2026, 12, 1, tzinfo=UTC),
        source_system="supabase",
        source_object=["x", "y"],
    )
    assert out.column_names == ["a", "_batch_id", "_ingested_at", "_source_system", "_source_object"]
    assert out.column("_source_object").to_pylist() == ["x", "y"]
    assert out.column("_ingested_at")[0].as_py() == "2026-12-01T00:00:00.000000Z"


def test_add_metadata_rejects_wrong_length_source_list():
    with pytest.raises(ValueError):
        add_metadata(
            pa.table({"a": ["1"]}),
            batch_id="b",
            ingested_at=datetime.now(UTC),
            source_system="s",
            source_object=["x", "y"],
        )


def test_unify_schemas_handles_drift():
    a = pa.table({"x": ["1"], "y": ["2"]})
    b = pa.table({"x": ["3"], "z": ["4"]})
    out = unify_schemas([a, b])
    assert out.column_names == ["x", "y", "z"]
    assert out.to_pylist()[1] == {"x": "3", "y": None, "z": "4"}
