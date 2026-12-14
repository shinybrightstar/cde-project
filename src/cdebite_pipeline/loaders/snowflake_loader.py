"""Snowflake loader: COPY INTO the RAW schema from an external stage on the lake bucket.

The stage (created by Terraform) points at the lake bucket root through a storage
integration, so Snowflake reads S3 with its own IAM role and no AWS keys are stored
in Snowflake. Only files not yet present in the table (by ``_lake_file``) are named in
the COPY, which keeps loads idempotent beyond Snowflake's 64-day load history.
"""

from __future__ import annotations

import posixpath
from pathlib import Path

import pyarrow.parquet as pq

from cdebite_pipeline.config import Settings
from cdebite_pipeline.entities import Entity
from cdebite_pipeline.lake import Lake
from cdebite_pipeline.log import get_logger

log = get_logger(__name__)

COPY_FILES_LIMIT = 1000  # Snowflake accepts at most 1000 names in a FILES list.


def copy_file_names(entity_prefix: str, relative_paths: list[str]) -> str:
    """Format stage-relative file names for a Snowflake COPY FILES clause."""
    prefix = entity_prefix.rstrip("/") + "/"
    names = [posixpath.normpath(path).removeprefix(prefix) for path in relative_paths]
    return ", ".join("'" + name.replace("'", "''") + "'" for name in names)


def _ident(name: str) -> str:
    """Snowflake identifiers are created unquoted (upper-case), so dbt can reference them in any case."""
    if not name.replace("_", "").isalnum():
        raise ValueError(f"Unsafe identifier: {name!r}")
    return name.upper()


def _load_private_key(path: str) -> bytes:
    from cryptography.hazmat.primitives import serialization

    key = serialization.load_pem_private_key(Path(path).read_bytes(), password=None)
    return key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


class SnowflakeLoader:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.lake = Lake(settings.lake_uri, settings.aws_region)

    def _connect(self):
        import snowflake.connector

        s = self.settings
        if not (s.snowflake_account and s.snowflake_user):
            raise RuntimeError("SNOWFLAKE_ACCOUNT and SNOWFLAKE_LOADER_USER must be set")
        auth: dict = {}
        if s.snowflake_private_key_path:
            auth["private_key"] = _load_private_key(s.snowflake_private_key_path)
        elif s.snowflake_password:
            auth["password"] = s.snowflake_password
        else:
            raise RuntimeError("Set SNOWFLAKE_PRIVATE_KEY_PATH (preferred) or SNOWFLAKE_PASSWORD")
        return snowflake.connector.connect(
            account=s.snowflake_account,
            user=s.snowflake_user,
            role=s.snowflake_role,
            warehouse=s.snowflake_warehouse,
            database=s.snowflake_database,
            schema=s.snowflake_raw_schema,
            application="cdebite_ingestion",
            **auth,
        )

    def load_entity(self, entity: Entity) -> dict:
        table = f"{_ident(self.settings.snowflake_raw_schema)}.{_ident(entity.raw_table)}"
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                f"create table if not exists {table} "
                "(_lake_file varchar, _loaded_at timestamp_ntz default current_timestamp())"
            )
            cur.execute(f"select distinct _lake_file from {table}")
            entity_prefix = self.lake.relative(self.lake.entity_dir(entity))
            # METADATA$FILENAME is the path relative to the stage root; tolerate a path
            # relative to the entity folder as well so a mismatch can never cause a reload.
            loaded = {
                name if name.startswith("raw/") else f"{entity_prefix}/{name}"
                for (name,) in cur.fetchall()
                if name
            }
            files = [f for f in self.lake.list_files(entity) if self.lake.relative(f) not in loaded]
            if not files:
                log.info("%s: no new lake files to load", table)
                return {"entity": entity.name, "files_loaded": 0, "rows_loaded": 0}

            # Schema drift: add any column present in the new files but missing in the table.
            cur.execute(f"describe table {table}")
            existing = {r[0].upper() for r in cur.fetchall()}
            for path in files:
                with self.lake.fs.open_input_file(path) as f:
                    schema = pq.read_schema(f)
                for col in schema.names:
                    if col.upper() not in existing:
                        log.info("Adding column %s to %s", col, table)
                        cur.execute(f"alter table {table} add column {_ident(col)} varchar")
                        existing.add(col.upper())

            rows = 0
            relative = [self.lake.relative(f) for f in files]
            for i in range(0, len(relative), COPY_FILES_LIMIT):
                batch = relative[i : i + COPY_FILES_LIMIT]
                names = copy_file_names(entity_prefix, batch)
                cur.execute(
                    f"""
                    copy into {table}
                    from @{self.settings.snowflake_stage}/{entity_prefix}/
                    files = ({names})
                    file_format = (type = parquet)
                    match_by_column_name = case_insensitive
                    include_metadata = (_lake_file = metadata$filename)
                    on_error = abort_statement
                    """
                )
                for result in cur.fetchall():
                    # COPY returns one row per file: (file, status, rows_parsed, rows_loaded, ...)
                    rows += int(result[3] or 0)
            log.info("Loaded %d file(s), %d rows into %s", len(files), rows, table)
            return {"entity": entity.name, "files_loaded": len(files), "rows_loaded": rows}
        finally:
            conn.close()
