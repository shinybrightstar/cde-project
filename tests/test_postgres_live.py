"""The live Postgres extractor against a fake psycopg2 connection (no database needed)."""

from datetime import datetime

from cdebite_pipeline.entities import get_entity
from cdebite_pipeline.extractors.postgres import PostgresExtractor


class FakeCursor:
    def __init__(self, conn, named=False):
        self.conn, self.named, self.description, self._rows = conn, named, None, []
        self.itersize = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, query, params=()):
        text = query if isinstance(query, str) else repr(query)  # psycopg2 Composed
        self.conn.queries.append((text, params))
        if "information_schema.tables" in text:
            self._rows = [("Orders",)]
        elif "information_schema.columns" in text:
            self._rows = [("order_id", "uuid"), ("updated_at", "timestamp with time zone")]
        else:
            self.description = [("order_id",), ("updated_at",)]
            self._rows = list(self.conn.data)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows

    def fetchmany(self, n):
        out, self._rows = self._rows[:n], self._rows[n:]
        return out


class FakeConn:
    def __init__(self, data):
        self.data, self.queries, self.closed = data, [], False

    def cursor(self, name=None):
        return FakeCursor(self, named=name is not None)

    def close(self):
        self.closed = True


def test_incremental_query_and_watermark(settings, monkeypatch):
    data = [("A", datetime(2026, 10, 1, 9)), ("B", datetime(2026, 10, 2, 9))]
    conn = FakeConn(data)
    monkeypatch.setattr(PostgresExtractor, "_connect", lambda self: conn)

    ex = PostgresExtractor(settings, get_entity("orders"), {"watermark": "2026-10-01T00:00:00"})
    rows = [r for c in ex.chunks() for r in c.table.to_pylist()]

    assert [r["order_id"] for r in rows] == ["A", "B"]
    select_sql, params = conn.queries[-1]
    assert "where" in select_sql.lower() and params == (datetime(2026, 10, 1),)
    assert ex.new_state["watermark"] == "2026-10-02T09:00:00"
    assert ex.new_state["incremental"] is True
    assert conn.closed
