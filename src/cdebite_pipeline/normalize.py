"""Light, lossless normalisation applied before data lands in the raw lake.

The raw layer deliberately does *not* clean values (that is dbt's job). It only:

* standardises column names to snake_case, so ``UserID``, ``user id`` and
  ``user_id`` all land in the same column across batches;
* stores every value as a string (nested structs as JSON), so messy or drifting
  source types (``"12"`` vs ``12`` vs ``12.0``) never break a load and nothing
  is silently coerced. Typing happens in the dbt staging layer;
* appends ingestion metadata columns.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from decimal import Decimal

import pyarrow as pa
import pyarrow.compute as pc

METADATA_COLUMNS = ("_batch_id", "_ingested_at", "_source_system", "_source_object")

_CAMEL_1 = re.compile(r"(.)([A-Z][a-z]+)")
_CAMEL_2 = re.compile(r"([a-z0-9])([A-Z])")
_NON_ALNUM = re.compile(r"[^0-9a-zA-Z]+")


def to_snake_case(name: str) -> str:
    """Snake-case a column name.

    ``'Order ID'`` -> ``order_id``; ``'placedAt'`` -> ``placed_at``; ``' Promo-Code '`` -> ``promo_code``.
    """
    s = name.strip()
    s = _CAMEL_1.sub(r"\1_\2", s)
    s = _CAMEL_2.sub(r"\1_\2", s)
    s = _NON_ALNUM.sub("_", s).strip("_").lower()
    s = re.sub(r"_+", "_", s)
    if not s:
        s = "unnamed"
    if s[0].isdigit():
        s = f"c_{s}"
    return s


def normalize_column_names(names: list[str]) -> list[str]:
    """Snake-case every name and de-duplicate collisions with a numeric suffix."""
    seen: dict[str, int] = {}
    out = []
    for name in names:
        base = to_snake_case(name)
        if base in seen:
            seen[base] += 1
            out.append(f"{base}_{seen[base]}")
        else:
            seen[base] = 1
            out.append(base)
    return out


def _json_default(value: object) -> str:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


def _python_to_str(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, default=_json_default, sort_keys=True)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def column_to_string(column: pa.ChunkedArray | pa.Array) -> pa.Array:
    """Convert any Arrow column to a string column without losing information."""
    typ = column.type
    if pa.types.is_string(typ) or pa.types.is_large_string(typ):
        return pc.cast(column, pa.string())
    if pa.types.is_null(typ):
        return pa.nulls(len(column), pa.string())
    nested = (
        pa.types.is_struct(typ)
        or pa.types.is_list(typ)
        or pa.types.is_large_list(typ)
        or pa.types.is_map(typ)
    )
    if not nested and (pa.types.is_integer(typ) or pa.types.is_floating(typ) or pa.types.is_decimal(typ)):
        return pc.cast(column, pa.string())
    # Timestamps, dates, booleans, nested types: go through Python for exact ISO/JSON output.
    return pa.array([_python_to_str(v) for v in column.to_pylist()], type=pa.string())


def to_raw_table(table: pa.Table) -> pa.Table:
    """Snake-case column names and convert every column to string."""
    names = normalize_column_names(table.column_names)
    columns = [column_to_string(table.column(i)) for i in range(table.num_columns)]
    return pa.table(columns, names=names)


def add_metadata(
    table: pa.Table,
    *,
    batch_id: str,
    ingested_at: datetime,
    source_system: str,
    source_object: str | list[str],
) -> pa.Table:
    """Append the ingestion metadata columns (one value per row for source_object if a list)."""
    n = table.num_rows
    ingested = ingested_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if isinstance(source_object, list):
        if len(source_object) != n:
            raise ValueError("source_object list must have one entry per row")
        obj_col = pa.array(source_object, type=pa.string())
    else:
        obj_col = pa.array([source_object] * n, type=pa.string())
    for name, col in (
        ("_batch_id", pa.array([batch_id] * n, type=pa.string())),
        ("_ingested_at", pa.array([ingested] * n, type=pa.string())),
        ("_source_system", pa.array([source_system] * n, type=pa.string())),
        ("_source_object", obj_col),
    ):
        if name in table.column_names:
            table = table.drop_columns([name])
        table = table.append_column(name, col)
    return table


def unify_schemas(tables: list[pa.Table]) -> pa.Table:
    """Concatenate string tables whose column sets differ (schema drift across files)."""
    if not tables:
        return pa.table({})
    all_cols: list[str] = []
    for t in tables:
        for c in t.column_names:
            if c not in all_cols:
                all_cols.append(c)
    aligned = []
    for t in tables:
        cols = [t.column(c) if c in t.column_names else pa.nulls(t.num_rows, pa.string()) for c in all_cols]
        aligned.append(pa.table(cols, names=all_cols))
    return pa.concat_tables(aligned)
