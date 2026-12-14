"""Common extractor interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass

import pyarrow as pa

from cdebite_pipeline.config import Settings
from cdebite_pipeline.entities import Entity


@dataclass
class Chunk:
    """A piece of extracted data, already converted to the raw string schema."""

    table: pa.Table
    # Where the rows came from: one value for the chunk, or one per row.
    source_object: str | list[str]


class Extractor(ABC):
    """Reads one entity from its source.

    ``chunks()`` yields the data; once it is exhausted, ``new_state`` holds the
    incremental state (watermark or file manifest) to persist for the next run.
    """

    def __init__(self, settings: Settings, entity: Entity, state: dict) -> None:
        self.settings = settings
        self.entity = entity
        self.state = state
        self.new_state: dict = dict(state)

    @abstractmethod
    def chunks(self) -> Iterator[Chunk]: ...
