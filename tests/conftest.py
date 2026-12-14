import pytest

from cdebite_pipeline.config import Settings


@pytest.fixture
def settings(tmp_path):
    """Settings pointing at throwaway local folders (sample mode, DuckDB warehouse)."""
    return Settings(
        source_mode="sample",
        lake_uri=str(tmp_path / "lake"),
        sample_root=str(tmp_path / "sources"),
        warehouse="duckdb",
        duckdb_path=str(tmp_path / "wh.duckdb"),
        pg_lookback_minutes=0,
    )
