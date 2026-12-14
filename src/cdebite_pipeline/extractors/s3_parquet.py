"""Extractor for the partitioned Parquet event and GPS streams on S3.

Incremental strategy: a manifest of every object already processed (path plus a
size/mtime signature). Each run lists the entity prefix and processes only new or
changed objects. Because the run compares *objects* rather than *dates*, a partition
for an earlier day that lands late is still picked up the next time the pipeline runs.

The same code reads a local folder when ``EVENTS_SOURCE_URI`` is a path (sample mode).
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Iterator

import pyarrow as pa
import pyarrow.fs as pafs
import pyarrow.parquet as pq

from cdebite_pipeline.extractors.base import Chunk, Extractor
from cdebite_pipeline.lake import filesystem_for
from cdebite_pipeline.log import get_logger
from cdebite_pipeline.normalize import to_raw_table

log = get_logger(__name__)

_PARTITION = re.compile(r"(year|month|day)=(\d+)")


def partition_values(path: str) -> dict[str, str]:
    """Hive-style partition values from a key, e.g. ``.../year=2026/month=10/day=03/x.parquet``."""
    return {k: v for k, v in _PARTITION.findall(path)}


def file_signature(info: pafs.FileInfo) -> str:
    mtime = info.mtime.isoformat() if info.mtime else ""
    return f"{info.size}:{mtime}"


class S3ParquetExtractor(Extractor):
    def _source_root(self) -> str:
        if self.settings.source_mode == "sample":
            return posixpath.join(self.settings.sample_root, "s3")
        return self.settings.events_source_uri

    def list_source_files(self) -> tuple[pafs.FileSystem, list[pafs.FileInfo]]:
        fs, root = filesystem_for(self._source_root(), self.settings.aws_region)
        base = posixpath.join(root, self.entity.source_object)
        if fs.get_file_info(base).type == pafs.FileType.NotFound:
            raise RuntimeError(f"Source prefix not found: {base}")
        infos = fs.get_file_info(pafs.FileSelector(base, recursive=True))
        files = [i for i in infos if i.type == pafs.FileType.File and i.path.endswith(".parquet")]
        return fs, sorted(files, key=lambda i: i.path)

    def chunks(self) -> Iterator[Chunk]:
        fs, files = self.list_source_files()
        processed: dict[str, str] = dict(self.state.get("processed", {}))
        todo = [f for f in files if processed.get(f.path) != file_signature(f)]
        log.info(
            "%s: %d objects at source, %d already processed, %d to read",
            self.entity.name,
            len(files),
            len(files) - len(todo),
            len(todo),
        )
        for info in todo:
            table = to_raw_table(pq.read_table(info.path, filesystem=fs))
            # Keep partition values as columns even if the file itself does not contain them.
            for key, value in partition_values(info.path).items():
                if key not in table.column_names:
                    table = table.append_column(key, pa.array([value] * table.num_rows, pa.string()))
            processed[info.path] = file_signature(info)
            # The manifest is only persisted by the pipeline after the batch is written,
            # so a failure mid-run means these files are simply read again next time.
            self.new_state["processed"] = processed
            if table.num_rows:
                yield Chunk(table, info.path)
        self.new_state["processed"] = processed
