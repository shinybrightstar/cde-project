"""Command line entry point.

Examples::

    cdebite extract --entity orders
    cdebite extract --source supabase
    cdebite load --all
    cdebite run --all            # extract then load everything
    cdebite list
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

from cdebite_pipeline.entities import ENTITIES, Source, entities_for


def _selected(args: argparse.Namespace) -> list[str]:
    if args.entity:
        return args.entity
    if args.source:
        return [e.name for e in entities_for(Source(args.source))]
    if args.all:
        return list(ENTITIES)
    raise SystemExit("Choose --entity NAME, --source SOURCE or --all")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cdebite", description="CDEBite ingestion pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="List entities")
    for name in ("extract", "load", "run"):
        p = sub.add_parser(name)
        p.add_argument("--entity", action="append", choices=sorted(ENTITIES))
        p.add_argument("--source", choices=[s.value for s in Source])
        p.add_argument("--all", action="store_true")
        if name != "load":
            p.add_argument(
                "--batch-id",
                default=datetime.now(UTC).strftime("manual_%Y%m%dT%H%M%S"),
                help="Re-using a batch id overwrites that batch (idempotent retries)",
            )
    args = parser.parse_args(argv)

    if args.command == "list":
        for e in ENTITIES.values():
            print(f"{e.source.value:10} {e.name:34} pk={e.primary_key:18} mode={e.mode.value}")
        return 0

    from cdebite_pipeline.pipeline import extract_entity, load_entity

    results = []
    for name in _selected(args):
        if args.command in ("extract", "run"):
            results.append(extract_entity(name, args.batch_id))
        if args.command in ("load", "run"):
            results.append(load_entity(name))
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
