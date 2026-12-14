"""DuckDB loader for local development and CI: the same raw tables as Snowflake, on a laptop."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa

from cdebite_pipeline.config import Settings
from cdebite_pipeline.entities import Entity
from cdebite_pipeline.lake import Lake
from cdebite_pipeline.log import get_logger

log = get_logger(__name__)


def _exec(con, sql: str, params: list | None = None) -> list:
    """Run a statement and consume its result (newer DuckDB requires results to be drained)."""
    cur = con.execute(sql, params) if params is not None else con.execute(sql)
    try:
        return cur.fetchall()
    except Exception:  # statements with no result set
        return []


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


class DuckDBLoader:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.lake = Lake(settings.lake_uri, settings.aws_region)

    def _connect(self):
        import duckdb

        Path(self.settings.duckdb_path).parent.mkdir(parents=True, exist_ok=True)
        con = duckdb.connect(self.settings.duckdb_path)
        _exec(con, "create schema if not exists raw")
        return con

    def load_entity(self, entity: Entity) -> dict:
        con = self._connect()
        try:
            table = f"raw.{_quote(entity.raw_table)}"
            exists = _exec(
                con,
                "select count(*) from information_schema.tables where table_schema='raw' and table_name=?",
                [entity.raw_table],
            )[0][0]
            loaded: set[str] = set()
            if exists:
                loaded = {r[0] for r in _exec(con, f"select distinct _lake_file from {table}")}

            files = [f for f in self.lake.list_files(entity) if self.lake.relative(f) not in loaded]
            rows = 0
            for path in files:
                rel = self.lake.relative(path)
                arrow = self.lake.read_file(path)
                arrow = arrow.append_column("_lake_file", pa.array([rel] * arrow.num_rows, pa.string()))
                con.register("incoming", arrow)
                _exec(con, "begin transaction")
                try:
                    if not exists:
                        _exec(con, f"create table {table} as select * from incoming limit 0")
                    current = {
                        r[0]
                        for r in _exec(
                            con,
                            "select column_name from information_schema.columns "
                            "where table_schema='raw' and table_name=?",
                            [entity.raw_table],
                        )
                    }
                    for col in arrow.column_names:
                        if col not in current:  # schema drift: a new source column appeared
                            log.info("Adding new column %s to %s", col, table)
                            _exec(con, f"alter table {table} add column {_quote(col)} varchar")
                    _exec(con, f"insert into {table} by name select * from incoming")
                    _exec(con, "commit")
                    exists = 1
                except Exception:
                    _exec(con, "rollback")
                    raise
                finally:
                    con.unregister("incoming")
                rows += arrow.num_rows
            log.info("Loaded %d file(s), %d rows into %s", len(files), rows, table)
            return {"entity": entity.name, "files_loaded": len(files), "rows_loaded": rows}
        finally:
            con.close()
