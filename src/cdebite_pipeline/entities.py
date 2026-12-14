"""Registry of the eleven source entities (plus the four sheets) and how each is ingested."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Source(StrEnum):
    SUPABASE = "supabase"
    S3_EVENTS = "s3_events"
    GSHEETS = "gsheets"


class Mode(StrEnum):
    # Pull only rows changed since the stored watermark (overlapping by a lookback window).
    WATERMARK = "watermark"
    # Process only S3 objects not yet recorded in the manifest (handles late partitions).
    NEW_FILES = "new_files"
    # Re-read the whole dataset each run (small, static sheets).
    SNAPSHOT = "snapshot"


@dataclass(frozen=True)
class Entity:
    name: str
    source: Source
    primary_key: str
    mode: Mode
    # Postgres table name / S3 prefix / sheet name, depending on the source.
    source_object: str
    # Column used for the incremental watermark (Postgres only).
    watermark_column: str | None = None

    @property
    def raw_table(self) -> str:
        """Name of the raw warehouse table, e.g. ``supabase__orders``."""
        return f"{self.source.value}__{self.name}"


ENTITIES: dict[str, Entity] = {
    e.name: e
    for e in [
        # --- Supabase Postgres --------------------------------------------------------
        Entity("users", Source.SUPABASE, "user_id", Mode.WATERMARK, "users", "updated_at"),
        Entity(
            "restaurants",
            Source.SUPABASE,
            "restaurant_id",
            Mode.WATERMARK,
            "restaurants",
            "updated_at",
        ),
        Entity("orders", Source.SUPABASE, "order_id", Mode.WATERMARK, "orders", "updated_at"),
        Entity(
            "order_items",
            Source.SUPABASE,
            "order_item_id",
            Mode.WATERMARK,
            "order_items",
            "created_at",
        ),
        Entity("payments", Source.SUPABASE, "payment_id", Mode.WATERMARK, "payments", "updated_at"),
        Entity("couriers", Source.SUPABASE, "courier_id", Mode.WATERMARK, "couriers", "created_at"),
        # --- S3 partitioned Parquet ---------------------------------------------------
        Entity("app_events", Source.S3_EVENTS, "event_id", Mode.NEW_FILES, "app_events"),
        Entity("driver_gps_pings", Source.S3_EVENTS, "ping_id", Mode.NEW_FILES, "driver_gps_pings"),
        # --- Google Sheets ------------------------------------------------------------
        Entity(
            "courier_shifts_incentives",
            Source.GSHEETS,
            "shift_id",
            Mode.SNAPSHOT,
            "courier_shifts_incentives",
        ),
        Entity(
            "marketing_campaigns_promos",
            Source.GSHEETS,
            "campaign_promo_id",
            Mode.SNAPSHOT,
            "marketing_campaigns_promos",
        ),
        Entity(
            "restaurant_commission_contracts",
            Source.GSHEETS,
            "contract_id",
            Mode.SNAPSHOT,
            "restaurant_commission_contracts",
        ),
        Entity(
            "support_refunds_disputes",
            Source.GSHEETS,
            "ticket_id",
            Mode.SNAPSHOT,
            "support_refunds_disputes",
        ),
    ]
}


def entities_for(source: Source | str) -> list[Entity]:
    source = Source(source)
    return [e for e in ENTITIES.values() if e.source == source]


def get_entity(name: str) -> Entity:
    try:
        return ENTITIES[name]
    except KeyError as exc:
        raise ValueError(f"Unknown entity '{name}'. Known: {sorted(ENTITIES)}") from exc
