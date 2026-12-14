"""Warehouse loaders: copy raw lake files into the warehouse RAW schema.

Both loaders are idempotent: each raw table records the lake file every row came
from (``_lake_file``), and a file already present in the table is never loaded again.
"""

from __future__ import annotations

from cdebite_pipeline.config import Settings


def make_loader(settings: Settings):
    if settings.warehouse == "duckdb":
        from cdebite_pipeline.loaders.duckdb_loader import DuckDBLoader

        return DuckDBLoader(settings)
    if settings.warehouse == "snowflake":
        from cdebite_pipeline.loaders.snowflake_loader import SnowflakeLoader

        return SnowflakeLoader(settings)
    raise ValueError(f"Unsupported WAREHOUSE '{settings.warehouse}' (use duckdb or snowflake)")
