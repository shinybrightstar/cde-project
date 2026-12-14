"""Supabase Postgres extractor with watermark-based incremental loads.

* The real table name is looked up case-insensitively (``Users`` vs ``users``).
* If the watermark column is a real timestamp/date type, only rows with
  ``watermark >= last_watermark - lookback`` are read. The overlap catches rows
  committed late with an older timestamp; duplicates this creates are removed in dbt.
* If the column is text (messy source) or missing, the table is read in full.
* Rows are streamed with a server-side cursor, so large tables never sit in memory.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pyarrow as pa

from cdebite_pipeline.extractors.base import Chunk, Extractor
from cdebite_pipeline.log import get_logger
from cdebite_pipeline.normalize import _python_to_str, to_raw_table

log = get_logger(__name__)

_TEMPORAL_TYPES = ("timestamp", "date")


def rows_to_table(columns: list[str], rows: list[tuple]) -> pa.Table:
    data = {c: [_python_to_str(r[i]) for r in rows] for i, c in enumerate(columns)}
    return to_raw_table(pa.table({c: pa.array(v, type=pa.string()) for c, v in data.items()}))


def _naive_utc(value: datetime) -> datetime:
    """Compare everything as naive UTC so mixed aware/naive values never clash."""
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def _as_datetime(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return _naive_utc(value)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    return None


def parse_text_timestamp(text: str | None) -> datetime | None:
    """Best-effort parse of a text timestamp (ISO, with or without zone, or DD/MM/YYYY HH:MM)."""
    if not text:
        return None
    text = text.strip()
    try:
        return _naive_utc(datetime.fromisoformat(text.replace("Z", "+00:00")))
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


class PostgresExtractor(Extractor):
    def _connect(self):
        import psycopg2

        from cdebite_pipeline.secrets import supabase_credentials

        creds = supabase_credentials(self.settings.supabase_ssm_parameter, self.settings.aws_region)
        log.info("Connecting to Postgres %r", creds)
        return psycopg2.connect(
            host=creds.host,
            port=creds.port,
            dbname=creds.dbname,
            user=creds.user,
            password=creds.password,
            sslmode=creds.sslmode,
            connect_timeout=30,
            application_name="cdebite_ingestion",
        )

    def _resolve_table(self, cur) -> tuple[str, dict[str, str]]:
        cur.execute(
            """
            select table_name from information_schema.tables
            where table_schema = %s and lower(table_name) = lower(%s)
            """,
            (self.settings.pg_schema, self.entity.source_object),
        )
        found = cur.fetchone()
        if not found:
            raise RuntimeError(
                f"Table '{self.entity.source_object}' not found in schema '{self.settings.pg_schema}'"
            )
        table = found[0]
        cur.execute(
            """
            select column_name, data_type from information_schema.columns
            where table_schema = %s and table_name = %s
            """,
            (self.settings.pg_schema, table),
        )
        return table, {name: dtype for name, dtype in cur.fetchall()}

    def chunks(self) -> Iterator[Chunk]:
        from psycopg2 import sql

        conn = self._connect()
        try:
            with conn.cursor() as cur:
                table, column_types = self._resolve_table(cur)
            wm_col = next(
                (c for c in column_types if c.lower() == (self.entity.watermark_column or "")),
                None,
            )
            incremental = wm_col is not None and column_types[wm_col].startswith(_TEMPORAL_TYPES)
            last_wm = self.state.get("watermark")

            query = sql.SQL("select * from {}.{}").format(
                sql.Identifier(self.settings.pg_schema), sql.Identifier(table)
            )
            params: tuple = ()
            if incremental and last_wm:
                since = datetime.fromisoformat(last_wm) - timedelta(minutes=self.settings.pg_lookback_minutes)
                query += sql.SQL(" where {} >= %s").format(sql.Identifier(wm_col))
                params = (since,)
                log.info("Incremental read of %s where %s >= %s", table, wm_col, since)
            else:
                reason = "first run" if incremental else "watermark column missing or not a timestamp"
                log.info("Full read of %s (%s)", table, reason)
            if incremental:
                query += sql.SQL(" order by {}").format(sql.Identifier(wm_col))

            max_wm: datetime | None = None
            source_object = f"{self.settings.pg_schema}.{table}"
            # A named (server-side) cursor streams rows instead of loading the whole table.
            with conn.cursor(name=f"cdebite_{self.entity.name}") as cur:
                cur.itersize = self.settings.pg_fetch_size
                cur.execute(query, params)
                columns: list[str] | None = None
                while rows := cur.fetchmany(self.settings.pg_fetch_size):
                    if columns is None:
                        columns = [d[0] for d in cur.description]
                    if incremental:
                        idx = columns.index(wm_col)
                        values = [v for r in rows if (v := _as_datetime(r[idx])) is not None]
                        if values:
                            chunk_max = max(values)
                            max_wm = chunk_max if max_wm is None else max(max_wm, chunk_max)
                    yield Chunk(rows_to_table(columns, rows), source_object)
            if max_wm is not None:
                self.new_state["watermark"] = max_wm.isoformat()
            self.new_state["incremental"] = incremental
        finally:
            conn.close()


class SamplePostgresExtractor(Extractor):
    """Reads synthetic CSV exports of the Supabase tables (local development and CI).

    Applies the same watermark logic as the live extractor so incremental behaviour
    can be exercised without database access.
    """

    def chunks(self) -> Iterator[Chunk]:
        path = Path(self.settings.sample_root) / "supabase" / f"{self.entity.source_object}.csv"
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
            rows = [tuple(v if v != "" else None for v in r) for r in reader]

        wm_col = self.entity.watermark_column
        last_wm = self.state.get("watermark")
        parsed: list[datetime | None] = []
        if wm_col in header:
            idx = header.index(wm_col)
            parsed = [parse_text_timestamp(r[idx]) for r in rows]
            if last_wm:
                since = parse_text_timestamp(last_wm) - timedelta(minutes=self.settings.pg_lookback_minutes)
                keep = [i for i, p in enumerate(parsed) if p is None or p >= since]
                rows = [rows[i] for i in keep]
                parsed = [parsed[i] for i in keep]
            if valid := [p for p in parsed if p is not None]:
                self.new_state["watermark"] = max(valid).isoformat()
        self.new_state["incremental"] = wm_col in header
        if rows:
            yield Chunk(rows_to_table(header, rows), f"sample.{self.entity.source_object}")
