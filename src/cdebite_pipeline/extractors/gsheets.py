"""Google Sheets extractor (service-account authentication).

The four trackers are static, so each run takes a full snapshot. Every value is
read as the text shown in the sheet, so formatting noise (``#``-prefixed IDs,
mixed-case promo codes, ``3:00`` vs ``03:00``) reaches the lake untouched and
is cleaned in dbt.
"""

from __future__ import annotations

import csv
import os
from collections.abc import Iterator
from pathlib import Path

import pyarrow as pa

from cdebite_pipeline.extractors.base import Chunk, Extractor
from cdebite_pipeline.log import get_logger
from cdebite_pipeline.normalize import to_raw_table

log = get_logger(__name__)


def values_to_table(values: list[list[str]]) -> pa.Table:
    """Header row + data rows -> string table. Pads ragged rows and drops blank ones."""
    if not values:
        return pa.table({})
    header = [h if h.strip() else f"column_{i + 1}" for i, h in enumerate(values[0])]
    width = len(header)
    rows = []
    for row in values[1:]:
        row = (list(row) + [""] * width)[:width]
        if any(str(v).strip() for v in row):
            rows.append([v if v != "" else None for v in row])
    cols = {h: pa.array([r[i] for r in rows], type=pa.string()) for i, h in enumerate(header)}
    return to_raw_table(pa.table(cols))


class GoogleSheetsExtractor(Extractor):
    def chunks(self) -> Iterator[Chunk]:
        import gspread

        sheet_id = self.settings.sheet_ids.get(self.entity.source_object)
        if not sheet_id:
            raise RuntimeError(f"No sheet id configured: set GSHEET_ID_{self.entity.source_object.upper()}")
        key_file = self.settings.google_service_account_file
        if not key_file or not Path(key_file).is_file():
            raise RuntimeError("GOOGLE_SERVICE_ACCOUNT_FILE is not set or does not exist")

        client = gspread.service_account(filename=key_file)
        spreadsheet = client.open_by_key(sheet_id)
        tab = os.environ.get(f"GSHEET_TAB_{self.entity.source_object.upper()}")
        worksheet = spreadsheet.worksheet(tab) if tab else spreadsheet.get_worksheet(0)
        values = worksheet.get_all_values()
        log.info(
            "Read %d rows from sheet '%s' / tab '%s'",
            max(len(values) - 1, 0),
            spreadsheet.title,
            worksheet.title,
        )
        self.new_state["last_snapshot_rows"] = max(len(values) - 1, 0)
        yield Chunk(values_to_table(values), f"gsheet:{sheet_id}/{worksheet.title}")


class SampleSheetsExtractor(Extractor):
    """Reads CSV exports of the sheets (local development and CI)."""

    def chunks(self) -> Iterator[Chunk]:
        path = Path(self.settings.sample_root) / "gsheets" / f"{self.entity.source_object}.csv"
        with path.open(newline="", encoding="utf-8") as f:
            values = list(csv.reader(f))
        self.new_state["last_snapshot_rows"] = max(len(values) - 1, 0)
        yield Chunk(values_to_table(values), f"sample:{path.name}")
