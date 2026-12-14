"""Generate a SYNTHETIC copy of all CDEBite sources for local development and CI.

The output mimics the column layout from the capstone brief (and, for the four
Google Sheets, the real sheet headers) and deliberately injects the kinds of grime
the brief warns about, so the cleaning logic can be tested end-to-end:

* duplicate rows / re-sent updates, duplicate payment retries and GPS pings
* casing and whitespace noise (emails, cities, promo codes, cuisines)
* mixed timestamp and date formats, single-digit hours ("3:00:00")
* nullable fields, '#'-prefixed upper-case order ids in the refunds sheet
* a late-arriving S3 partition (an old day's file written in a later run)

None of this is real CDEBite data. Usage::

    python scripts/generate_sample_data.py --out data/sample_sources [--seed 42]
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

CITIES = ["Lisbon", "Porto", "Braga", "Coimbra"]
CITY_WEIGHTS = [0.45, 0.3, 0.13, 0.12]
CUISINES = ["Pizza", "Sushi", "Burgers", "Portuguese", "Indian", "Tacos", "Chinese", "Vegan"]
VEHICLES = ["bicycle", "scooter", "motorcycle"]
PROMOS = [
    ("CMP-001", "WELCOME15", "percentage", 15, "ALL"),
    ("CMP-002", "save20", "fixed_amount", 5, "Lisbon"),
    ("CMP-003", "LUNCH10", "percentage", 15, "Coimbra"),
    ("CMP-004", "vip25", "fixed_amount", 5, "ALL"),
    ("CMP-005", "WEEKEND5", "percentage", 15, "Lisbon"),
]
FIRST = [
    "Ana",
    "João",
    "Maria",
    "Pedro",
    "Inês",
    "Tiago",
    "Sofia",
    "Rui",
    "Beatriz",
    "Miguel",
    "Carla",
    "Nuno",
]
LAST = [
    "Silva",
    "Santos",
    "Ferreira",
    "Pereira",
    "Costa",
    "Oliveira",
    "Rodrigues",
    "Martins",
    "Sousa",
    "Gomes",
]
MENU = {
    "main": [
        ("Margherita", 9.5),
        ("Salmon Roll", 12.0),
        ("Cheeseburger", 10.5),
        ("Bacalhau", 14.0),
        ("Chicken Tikka", 11.0),
        ("Beef Taco", 8.0),
        ("Kung Pao", 10.0),
        ("Buddha Bowl", 11.5),
    ],
    "side": [("Fries", 3.0), ("Salad", 4.0), ("Garlic Bread", 3.5)],
    "drink": [("Cola", 2.0), ("Water", 1.5), ("Lemonade", 2.5)],
    "dessert": [("Pastel de Nata", 1.8), ("Brownie", 3.5)],
}
START = datetime(2026, 10, 1)
DAYS = 31


def uid(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def messy_ts(rng: random.Random, ts: datetime | None, style_bias: float = 0.15) -> str | None:
    """Mostly ISO, sometimes another real-world format."""
    if ts is None:
        return None
    if rng.random() > style_bias:
        return ts.strftime("%Y-%m-%d %H:%M:%S")
    return rng.choice(
        [
            ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
            ts.strftime("%d/%m/%Y %H:%M"),
            ts.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00"),
            f"{ts.year}-{ts.month:02d}-{ts.day:02d} {ts.hour}:{ts.minute:02d}:{ts.second:02d}",
        ]
    )


def noisy(rng: random.Random, value: str, p: float = 0.12) -> str:
    if rng.random() > p:
        return value
    return rng.choice([value.lower(), value.upper(), f" {value} ", f"{value}  "])


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(["" if v is None else v for v in r])


def generate(out: Path, seed: int) -> dict[str, int]:
    rng = random.Random(seed)
    counts: dict[str, int] = {}

    # ------------------------------------------------------------------ couriers
    couriers = []
    for _ in range(150):
        couriers.append(
            {
                "courier_id": uid(rng),
                "full_name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                "phone_number": None
                if rng.random() < 0.05
                else f"+3519{rng.randint(10_000_000, 99_999_999)}",
                "city": rng.choices(CITIES, CITY_WEIGHTS)[0],
                "vehicle_type": rng.choice(VEHICLES),
                "created_at": START - timedelta(days=rng.randint(10, 300)),
            }
        )
    write_csv(
        out / "supabase/couriers.csv",
        ["courier_id", "full_name", "phone_number", "city", "vehicle_type", "created_at"],
        [
            [
                c["courier_id"],
                c["full_name"],
                c["phone_number"],
                noisy(rng, c["city"]),
                noisy(rng, c["vehicle_type"]),
                messy_ts(rng, c["created_at"]),
            ]
            for c in couriers
        ],
    )
    counts["couriers"] = len(couriers)

    # ------------------------------------------------------------------ restaurants
    restaurants = []
    for i in range(120):
        city = rng.choices(CITIES, CITY_WEIGHTS)[0]
        cuisine = CUISINES[i % len(CUISINES)]
        restaurants.append(
            {
                "restaurant_id": uid(rng),
                "restaurant_name": f"{rng.choice(LAST)} {cuisine} #{i + 1}",
                "cuisine_type": cuisine,
                "city": city,
                "street_address": f"Rua {rng.choice(LAST)} {rng.randint(1, 300)}",
                "latitude": round(38.72 + rng.uniform(-0.05, 0.05), 6),
                "longitude": round(-9.14 + rng.uniform(-0.05, 0.05), 6),
                "avg_prep_time_mins": rng.choice([10, 12, 15, 18, 20, 25]),
                "is_active": rng.choice(["true", "t", "1", "yes", "TRUE"])
                if rng.random() > 0.05
                else "false",
                "created_at": START - timedelta(days=rng.randint(40, 400)),
            }
        )
    rest_rows = []
    for r in restaurants:
        rest_rows.append(
            [
                r["restaurant_id"],
                r["restaurant_name"],
                noisy(rng, r["cuisine_type"]),
                noisy(rng, r["city"]),
                r["street_address"],
                r["latitude"],
                r["longitude"],
                r["avg_prep_time_mins"],
                r["is_active"],
                messy_ts(rng, r["created_at"]),
                messy_ts(rng, r["created_at"] + timedelta(days=5)),
            ]
        )
        if rng.random() < 0.05:  # a re-sent row with a newer update (duplicate key)
            rest_rows.append([*rest_rows[-1][:-1], messy_ts(rng, START + timedelta(days=3))])
    write_csv(
        out / "supabase/restaurants.csv",
        [
            "restaurant_id",
            "restaurant_name",
            "cuisine_type",
            "city",
            "street_address",
            "latitude",
            "longitude",
            "avg_prep_time_mins",
            "is_active",
            "created_at",
            "updated_at",
        ],
        rest_rows,
    )
    counts["restaurants"] = len(rest_rows)

    # ------------------------------------------------------------------ users
    users = []
    user_rows = []
    for _ in range(3000):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        signup = START - timedelta(days=rng.randint(0, 200), minutes=rng.randint(0, 1440))
        u = {"user_id": uid(rng), "city": rng.choices(CITIES, CITY_WEIGHTS)[0], "signup_at": signup}
        users.append(u)
        email = f"{first}.{last}{rng.randint(1, 999)}@{rng.choice(['gmail.com', 'sapo.pt', 'outlook.com'])}"
        email = rng.choice([email, email, email, email.upper(), f"  {email} ", email.title()])
        if rng.random() < 0.03:
            email = None
        row = [
            u["user_id"],
            f"{first} {last}",
            email,
            None if rng.random() < 0.08 else f"+3519{rng.randint(10_000_000, 99_999_999)}",
            noisy(rng, u["city"]),
            messy_ts(rng, signup),
            rng.choice(["active", "active", "active", "ACTIVE", "suspended", "deleted"]),
            messy_ts(rng, signup + timedelta(days=1)),
        ]
        user_rows.append(row)
        if rng.random() < 0.06:  # duplicate with later update
            dup = list(row)
            dup[-1] = messy_ts(rng, START + timedelta(days=rng.randint(1, 20)))
            user_rows.append(dup)
    write_csv(
        out / "supabase/users.csv",
        [
            "user_id",
            "full_name",
            "email",
            "phone_number",
            "city",
            "signup_at",
            "account_status",
            "updated_at",
        ],
        user_rows,
    )
    counts["users"] = len(user_rows)

    # ------------------------------------------------------------------ shifts (sheet)
    shift_rows = []
    shifts_by_courier: dict[str, list[tuple[datetime, datetime]]] = {}
    sid = 0
    for day in range(DAYS):
        d = START + timedelta(days=day)
        for c in rng.sample(couriers, 40):
            start_h = rng.choice([10, 11, 12, 14, 17, 18, 19])
            start = d.replace(hour=start_h)
            end = start + timedelta(hours=rng.choice([4, 6, 8]))
            sid += 1
            shifts_by_courier.setdefault(c["courier_id"], []).append((start, end))

            def fmt(t: datetime) -> str:
                return f"{t:%Y-%m-%d} {t.hour}:{t:%M:%S}"

            shift_rows.append(
                [
                    f"SHF-{sid:05d}",
                    c["courier_id"],
                    c["city"],
                    c["vehicle_type"],
                    fmt(start),
                    fmt(end),
                    rng.choice([12, 14, 16]),
                    rng.choice([1.5, 2, 3]),
                ]
            )
    write_csv(
        out / "gsheets/courier_shifts_incentives.csv",
        [
            "shift_id",
            "courier_id",
            "city",
            "vehicle_type",
            "shift_start_ts",
            "shift_end_ts",
            "base_hourly_rate",
            "peak_bonus_per_order",
        ],
        shift_rows,
    )
    counts["courier_shifts_incentives"] = len(shift_rows)

    # ------------------------------------------------------------------ contracts / promos (sheets)
    contract_rows = []
    for i, r in enumerate(restaurants):
        pct1 = rng.choice([15, 20, 25, 17.5, 12.5])
        pct2 = pct1 if rng.random() < 0.7 else rng.choice([18, 22.5, 23, 28])
        contract_rows.append(
            [
                f"CTR-{2 * i + 1:04d}",
                r["restaurant_id"],
                r["restaurant_name"],
                pct1,
                150,
                "2026-09-01",
                "2026-10-16",
            ]
        )
        contract_rows.append(
            [
                f"CTR-{2 * i + 2:04d}",
                r["restaurant_id"],
                r["restaurant_name"],
                pct2,
                0,
                "2026-10-17",
                "2099-12-31",
            ]
        )
    write_csv(
        out / "gsheets/restaurant_commission_contracts.csv",
        [
            "contract_id",
            "restaurant_id",
            "restaurant_name",
            "commission_pct",
            "onboarding_fee",
            "effective_from",
            "effective_to",
        ],
        contract_rows,
    )
    write_csv(
        out / "gsheets/marketing_campaigns_promos.csv",
        [
            "campaign_promo_id",
            "campaign_name",
            "promo_code",
            "discount_type",
            "discount_value",
            "min_order_subtotal",
            "start_date",
            "end_date",
            "target_city",
        ],
        [
            [cid, f"{code.upper()} Growth Push", code, dt, val, 12, "2026-09-26", "2026-11-16", city]
            for cid, code, dt, val, city in PROMOS
        ],
    )
    counts["restaurant_commission_contracts"] = len(contract_rows)
    counts["marketing_campaigns_promos"] = len(PROMOS)

    # ------------------------------------------------------------------ orders, items, payments, events, gps
    order_rows, item_rows, payment_rows, refund_rows = [], [], [], []
    events: dict[str, list[dict]] = {}
    pings: dict[str, list[dict]] = {}
    item_id = pay_id = ticket = 0

    def add_event(day_key: str, **kw) -> None:
        events.setdefault(day_key, []).append(kw)

    for _ in range(9000):
        u = rng.choice(users)
        r = rng.choice([x for x in restaurants if x["city"] == u["city"]] or restaurants)
        day = rng.randint(0, DAYS - 1)
        hour = rng.choices(range(10, 24), weights=[2, 4, 9, 9, 4, 2, 2, 3, 8, 10, 9, 5, 2, 1])[0]
        placed = START + timedelta(
            days=day, hours=hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59)
        )
        session = uid(rng)
        platform = rng.choice(["ios", "android", "web"])
        dk = placed.strftime("%Y-%m-%d")
        # Funnel events for this (converting) session, plus some abandoned sessions below.
        t = placed - timedelta(minutes=rng.randint(4, 15))
        for name in ("app_open", "restaurant_view", "add_to_cart", "checkout_started"):
            add_event(
                dk,
                event_id=uid(rng),
                session_id=session,
                user_id=u["user_id"],
                order_id=None,
                restaurant_id=r["restaurant_id"] if name != "app_open" else None,
                event_name=name,
                ts=t,
                platform=platform,
                city=u["city"],
            )
            t += timedelta(minutes=rng.randint(1, 3))

        n_items = rng.randint(1, 4)
        subtotal = 0.0
        oid = uid(rng)
        for _i in range(n_items):
            cat = rng.choice(list(MENU))
            name, price = rng.choice(MENU[cat])
            qty = rng.choice([1, 1, 1, 2, 3])
            item_id += 1
            line = round(price * qty, 2)
            subtotal += line
            item_rows.append(
                [
                    f"itm_{item_id:07d}",
                    oid,
                    name,
                    noisy(rng, cat),
                    qty,
                    price,
                    None if rng.random() < 0.01 else line,
                    messy_ts(rng, placed),
                ]
            )
        subtotal = round(subtotal, 2)
        promo = None
        discount = 0.0
        if rng.random() < 0.22:
            _cid, code, dtype, val, pcity = rng.choice(PROMOS)
            if pcity in ("ALL", u["city"]) and subtotal >= 12:
                promo = rng.choice([code, code.lower(), code.upper(), f" {code}"])
                discount = round(subtotal * val / 100, 2) if dtype == "percentage" else float(val)
        fee = rng.choice([0.99, 1.49, 1.99, 2.49, 2.99])
        total = round(subtotal + fee - discount, 2)

        cancelled = rng.random() < 0.07
        courier = None
        preparing = placed + timedelta(minutes=rng.randint(1, 4))
        prep = r["avg_prep_time_mins"] + rng.randint(-4, 15)
        picked = preparing + timedelta(minutes=max(prep, 3))
        transit = rng.randint(6, 22) + (7 if hour in (12, 13, 19, 20) else 0)
        delivered = picked + timedelta(minutes=transit)
        city_couriers = [c for c in couriers if c["city"] == r["city"]] or couriers
        if not cancelled:
            # Prefer a courier who is on shift at pickup time.
            on_shift = [
                c
                for c in city_couriers
                if any(s <= picked <= e for s, e in shifts_by_courier.get(c["courier_id"], []))
            ]
            courier = rng.choice(on_shift or city_couriers)
        status = "cancelled" if cancelled else rng.choice(["delivered"] * 12 + ["Delivered", "DELIVERED "])
        updated = (placed + timedelta(minutes=5)) if cancelled else delivered
        row = [
            oid,
            u["user_id"],
            r["restaurant_id"],
            courier["courier_id"] if courier else None,
            promo,
            status,
            subtotal,
            fee,
            discount,
            total,
            messy_ts(rng, placed),
            messy_ts(rng, preparing),
            None if cancelled else messy_ts(rng, picked),
            None if cancelled else messy_ts(rng, delivered),
            messy_ts(rng, placed + timedelta(minutes=5)) if cancelled else None,
            messy_ts(rng, updated),
        ]
        order_rows.append(row)
        if rng.random() < 0.04:  # earlier version of the same order re-sent (should lose to latest)
            older = list(row)
            older[5] = "preparing"
            older[13] = None
            older[15] = messy_ts(rng, preparing)
            order_rows.append(older)

        # Payments: failed attempts then success; occasional exact duplicate retry row.
        attempts = rng.choices([1, 2, 3], weights=[85, 12, 3])[0]
        for a in range(1, attempts + 1):
            pay_id += 1
            ok = a == attempts and not (cancelled and rng.random() < 0.5)
            pstatus = "succeeded" if ok else rng.choice(["failed", "declined", "FAILED"])
            prow = [
                f"pay_{pay_id:07d}",
                oid,
                rng.choice(["card", "mbway", "paypal", "Card"]),
                pstatus,
                total,
                rng.choice(["EUR", "eur", "EUR"]),
                f"txn_{uid(rng)[:12]}",
                a,
                messy_ts(rng, placed + timedelta(seconds=30 * a)),
                messy_ts(rng, placed + timedelta(seconds=30 * a + 5)),
            ]
            payment_rows.append(prow)
            if rng.random() < 0.03:
                payment_rows.append(list(prow))
        if cancelled and rng.random() < 0.5:
            pay_id += 1
            payment_rows.append(
                [
                    f"pay_{pay_id:07d}",
                    oid,
                    "card",
                    "refunded",
                    total,
                    "EUR",
                    f"txn_{uid(rng)[:12]}",
                    attempts + 1,
                    messy_ts(rng, placed + timedelta(minutes=10)),
                    messy_ts(rng, placed + timedelta(minutes=10)),
                ]
            )

        add_event(
            dk,
            event_id=uid(rng),
            session_id=session,
            user_id=u["user_id"],
            order_id=oid,
            restaurant_id=r["restaurant_id"],
            event_name="order_placed",
            ts=placed,
            platform=platform,
            city=u["city"],
            promo_code=promo,
            order_total=total,
        )

        # Support tickets (sheet) for a minority of delivered orders.
        if not cancelled and rng.random() < 0.06:
            ticket += 1
            reason = (
                "late_delivery" if transit > 30 else rng.choice(["cold_food", "missing_item", "wrong_order"])
            )
            shown_id = f"#{oid.upper()}" if rng.random() < 0.33 else oid
            created = delivered + timedelta(minutes=rng.randint(5, 600))
            refund_rows.append(
                [
                    f"TKT-{ticket:05d}",
                    shown_id,
                    reason,
                    round(min(total, rng.uniform(3, total)), 2),
                    rng.choice(["approved", "pending"]),
                    f"{created:%Y-%m-%d} {created.hour}:{created:%M}",
                ]
            )

        # GPS pings between pickup and delivery, with duplicates.
        if courier:
            t = picked
            lat, lon = r["latitude"], r["longitude"]
            while t <= delivered:
                ping = {
                    "ping_id": uid(rng),
                    "courier_id": courier["courier_id"],
                    "order_id": oid,
                    "ts": t,
                    "lat": round(lat, 6),
                    "lon": round(lon, 6),
                    "speed": round(rng.uniform(5, 45), 1),
                    "heading": rng.randint(0, 359),
                    "acc": round(rng.uniform(3, 30), 1),
                    "status": "en_route",
                    "battery": rng.randint(15, 100),
                }
                pings.setdefault(t.strftime("%Y-%m-%d"), []).append(ping)
                if rng.random() < 0.05:  # same ping delivered twice (new id, same payload)
                    pings[t.strftime("%Y-%m-%d")].append({**ping, "ping_id": uid(rng)})
                lat += rng.uniform(-0.002, 0.002)
                lon += rng.uniform(-0.002, 0.002)
                t += timedelta(minutes=3)

    # Abandoned sessions (funnel drop-off)
    for _ in range(6000):
        u = rng.choice(users)
        day = rng.randint(0, DAYS - 1)
        t = START + timedelta(days=day, hours=rng.randint(9, 23), minutes=rng.randint(0, 59))
        session = uid(rng)
        platform = rng.choice(["ios", "android", "web"])
        steps = ["app_open", "restaurant_view", "add_to_cart", "checkout_started"][
            : rng.choice([1, 1, 2, 2, 3, 4])
        ]
        r = rng.choice(restaurants)
        for name in steps:
            add_event(
                t.strftime("%Y-%m-%d"),
                event_id=uid(rng),
                session_id=session,
                user_id=u["user_id"],
                order_id=None,
                restaurant_id=r["restaurant_id"] if name != "app_open" else None,
                event_name=name,
                ts=t,
                platform=platform,
                city=u["city"],
            )
            t += timedelta(minutes=rng.randint(1, 4))

    write_csv(
        out / "supabase/orders.csv",
        [
            "order_id",
            "user_id",
            "restaurant_id",
            "courier_id",
            "promo_code",
            "order_status",
            "subtotal_amount",
            "delivery_fee",
            "discount_amount",
            "total_amount",
            "placed_at",
            "preparing_at",
            "picked_up_at",
            "delivered_at",
            "cancelled_at",
            "updated_at",
        ],
        order_rows,
    )
    write_csv(
        out / "supabase/order_items.csv",
        [
            "order_item_id",
            "order_id",
            "item_name",
            "item_category",
            "quantity",
            "unit_price",
            "line_total",
            "created_at",
        ],
        item_rows,
    )
    write_csv(
        out / "supabase/payments.csv",
        [
            "payment_id",
            "order_id",
            "payment_method",
            "payment_status",
            "amount",
            "currency",
            "provider_txn_ref",
            "attempt_number",
            "created_at",
            "updated_at",
        ],
        payment_rows,
    )
    write_csv(
        out / "gsheets/support_refunds_disputes.csv",
        ["ticket_id", "order_id", "reason", "refund_amount", "status", "created_at"],
        refund_rows,
    )
    counts.update(
        orders=len(order_rows),
        order_items=len(item_rows),
        payments=len(payment_rows),
        support_refunds_disputes=len(refund_rows),
    )

    # ------------------------------------------------------------------ S3 parquet partitions
    props_type = pa.struct(
        [("screen", pa.string()), ("order_total", pa.float64()), ("items_in_cart", pa.int32())]
    )
    n_events = n_pings = 0
    for day_key, rows in sorted(events.items()):
        d = datetime.fromisoformat(day_key)
        dupes = [dict(e) for e in rows if rng.random() < 0.02]  # exact duplicate events
        rows = rows + dupes
        recs = {
            "event_id": [e["event_id"] for e in rows],
            "session_id": [e["session_id"] for e in rows],
            "user_id": [e["user_id"] for e in rows],
            "order_id": [e.get("order_id") for e in rows],
            "restaurant_id": [e.get("restaurant_id") for e in rows],
            "event_name": [e["event_name"] if rng.random() > 0.05 else e["event_name"].upper() for e in rows],
            "event_timestamp": [messy_ts(rng, e["ts"], 0.1) for e in rows],
            "ingested_at": [(e["ts"] + timedelta(seconds=rng.randint(1, 120))).isoformat() for e in rows],
            "promo_code": [e.get("promo_code") for e in rows],
            "device_platform": [noisy(rng, e["platform"]) for e in rows],
            "app_version": [rng.choice(["5.1.0", "5.2.0", "5.2.1"]) for _ in rows],
            "city": [noisy(rng, e["city"]) for e in rows],
            "event_properties": pa.array(
                [
                    {
                        "screen": e["event_name"],
                        "order_total": e.get("order_total"),
                        "items_in_cart": rng.randint(1, 5)
                        if e["event_name"] in ("add_to_cart", "checkout_started")
                        else None,
                    }
                    for e in rows
                ],
                type=props_type,
            ),
            "year": [d.year] * len(rows),
            "month": [d.month] * len(rows),
            "day": [d.day] * len(rows),
        }
        path = out / f"s3/app_events/year={d.year}/month={d.month:02d}/day={d.day:02d}/part-0.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table(recs), path)
        n_events += len(rows)
    for day_key, rows in sorted(pings.items()):
        d = datetime.fromisoformat(day_key)
        recs = {
            "ping_id": [p["ping_id"] for p in rows],
            "courier_id": [p["courier_id"] for p in rows],
            "order_id": [p["order_id"] for p in rows],
            "ping_timestamp": pa.array([p["ts"] for p in rows], type=pa.timestamp("ms")),
            "received_at": pa.array(
                [p["ts"] + timedelta(seconds=rng.randint(1, 900)) for p in rows], type=pa.timestamp("ms")
            ),
            "latitude": [p["lat"] for p in rows],
            "longitude": [p["lon"] for p in rows],
            "speed_kmh": [p["speed"] for p in rows],
            "heading_deg": [p["heading"] for p in rows],
            "accuracy_m": [p["acc"] for p in rows],
            "courier_status": [p["status"] for p in rows],
            "battery_pct": [p["battery"] for p in rows],
            "year": [d.year] * len(rows),
            "month": [d.month] * len(rows),
            "day": [d.day] * len(rows),
        }
        path = out / f"s3/driver_gps_pings/year={d.year}/month={d.month:02d}/day={d.day:02d}/part-0.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table(recs), path)
        n_pings += len(rows)
    counts.update(app_events=n_events, driver_gps_pings=n_pings)
    (out / "README.txt").write_text(
        "SYNTHETIC sample data generated by scripts/generate_sample_data.py. Not real.\n"
    )
    (out / "counts.json").write_text(json.dumps(counts, indent=2))
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", default="data/sample_sources")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    counts = generate(Path(args.out), args.seed)
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
