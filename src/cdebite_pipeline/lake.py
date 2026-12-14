"""Raw data lake on S3 (or a local folder for development), written as Parquet.

Layout::

    <lake root>/raw/<source>/<entity>/ingest_date=YYYY-MM-DD/batch_id=<id>/part-00000.parquet
    <lake root>/_state/<source>/<entity>.json      # watermarks and processed-file manifests

A batch folder is deleted before it is written, so retrying a failed task with the
same batch id replaces its output instead of duplicating it (idempotent writes).
"""

from __future__ import annotations

import json
import posixpath
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

import pyarrow as pa
import pyarrow.fs as pafs
import pyarrow.parquet as pq

from cdebite_pipeline.entities import Entity
from cdebite_pipeline.log import get_logger

log = get_logger(__name__)

MAX_ROWS_PER_FILE = 500_000


def filesystem_for(uri: str, region: str | None = None) -> tuple[pafs.FileSystem, str]:
    """Return a pyarrow filesystem and the root path inside it for an s3:// or local URI."""
    if uri.startswith("s3://"):
        fs = pafs.S3FileSystem(region=region) if region else pafs.S3FileSystem()
        return fs, uri.removeprefix("s3://").rstrip("/")
    fs = pafs.LocalFileSystem()
    return fs, uri.removeprefix("file://").rstrip("/")


@dataclass
class Lake:
    uri: str
    region: str | None = None

    def __post_init__(self) -> None:
        self.fs, self.root = filesystem_for(self.uri, self.region)

    # ---------------------------------------------------------------- paths
    def entity_dir(self, entity: Entity) -> str:
        return posixpath.join(self.root, "raw", entity.source.value, entity.name)

    def batch_dir(self, entity: Entity, ingest_date: date, batch_id: str) -> str:
        return posixpath.join(
            self.entity_dir(entity),
            f"ingest_date={ingest_date.isoformat()}",
            f"batch_id={batch_id}",
        )

    def uri_for(self, path: str) -> str:
        return f"s3://{path}" if self.uri.startswith("s3://") else path

    def relative(self, path: str) -> str:
        """Path relative to the lake root (what a Snowflake stage pointed at the root sees)."""
        return posixpath.relpath(path, self.root)

    # ---------------------------------------------------------------- writes
    def write_batch(
        self, tables: Iterable[pa.Table], entity: Entity, ingest_date: date, batch_id: str
    ) -> tuple[list[str], int]:
        """Write a batch as Parquet part files, replacing any earlier attempt of the same batch.

        Returns the written file paths and the total row count. Empty chunks are skipped,
        and a batch with no rows leaves no folder behind.
        """
        target = self.batch_dir(entity, ingest_date, batch_id)
        if self.fs.get_file_info(target).type != pafs.FileType.NotFound:
            log.info("Batch folder %s already exists; replacing it (task retry)", target)
            self.fs.delete_dir(target)
        written: list[str] = []
        total = 0
        for table in tables:
            for offset in range(0, table.num_rows, MAX_ROWS_PER_FILE):
                chunk = table.slice(offset, MAX_ROWS_PER_FILE)
                if not written:
                    self.fs.create_dir(target, recursive=True)
                path = posixpath.join(target, f"part-{len(written):05d}.parquet")
                pq.write_table(chunk, path, filesystem=self.fs, compression="snappy")
                written.append(path)
                total += chunk.num_rows
        log.info("Wrote %s rows for %s to %s (%d file(s))", total, entity.name, target, len(written))
        return written, total

    # ---------------------------------------------------------------- reads
    def list_files(self, entity: Entity) -> list[str]:
        base = self.entity_dir(entity)
        if self.fs.get_file_info(base).type == pafs.FileType.NotFound:
            return []
        infos = self.fs.get_file_info(pafs.FileSelector(base, recursive=True))
        return sorted(i.path for i in infos if i.type == pafs.FileType.File and i.path.endswith(".parquet"))

    def read_file(self, path: str) -> pa.Table:
        return pq.read_table(path, filesystem=self.fs)

    # ---------------------------------------------------------------- state
    def _state_path(self, entity: Entity) -> str:
        return posixpath.join(self.root, "_state", entity.source.value, f"{entity.name}.json")

    def read_state(self, entity: Entity) -> dict:
        path = self._state_path(entity)
        if self.fs.get_file_info(path).type == pafs.FileType.NotFound:
            return {}
        with self.fs.open_input_stream(path) as f:
            return json.loads(f.read().decode("utf-8"))

    def write_state(self, entity: Entity, state: dict) -> None:
        path = self._state_path(entity)
        self.fs.create_dir(posixpath.dirname(path), recursive=True)
        with self.fs.open_output_stream(path) as f:
            f.write(json.dumps(state, indent=2, sort_keys=True, default=str).encode("utf-8"))
