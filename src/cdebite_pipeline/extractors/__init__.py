"""Extractor factory."""

from __future__ import annotations

from cdebite_pipeline.config import Settings
from cdebite_pipeline.entities import Entity, Source
from cdebite_pipeline.extractors.base import Chunk, Extractor


def make_extractor(settings: Settings, entity: Entity, state: dict) -> Extractor:
    sample = settings.source_mode == "sample"
    if entity.source == Source.SUPABASE:
        from cdebite_pipeline.extractors.postgres import PostgresExtractor, SamplePostgresExtractor

        cls = SamplePostgresExtractor if sample else PostgresExtractor
    elif entity.source == Source.S3_EVENTS:
        from cdebite_pipeline.extractors.s3_parquet import S3ParquetExtractor

        cls = S3ParquetExtractor
    elif entity.source == Source.GSHEETS:
        from cdebite_pipeline.extractors.gsheets import GoogleSheetsExtractor, SampleSheetsExtractor

        cls = SampleSheetsExtractor if sample else GoogleSheetsExtractor
    else:  # pragma: no cover
        raise ValueError(f"No extractor for source {entity.source}")
    return cls(settings, entity, state)


__all__ = ["Chunk", "Extractor", "make_extractor"]
