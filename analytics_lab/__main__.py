"""Run with python -m analytics_lab from the project root."""

import argparse
import logging
from pathlib import Path

from . import ingest, reporting, warehouse


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="Cache public extracts with checksum verification")
    build = commands.add_parser(
        "build", help="Rebuild the warehouse. Omitted sources use fixtures."
    )
    group = build.add_mutually_exclusive_group()
    group.add_argument("--ga4", type=Path, help="Local event export CSV from export_ga4.sql")
    group.add_argument("--marts", type=Path, help="Directory of pinned GA4 parquet extracts")
    build.add_argument("--hillstrom", type=Path, help="Original full experiment CSV")
    commands.add_parser("report", help="Export warehouse analyses")
    args = parser.parse_args()
    if args.command == "fetch":
        ingest.fetch(Path("data/downloads"))
    elif args.command == "build":
        warehouse.build(ga4=args.ga4, hillstrom=args.hillstrom, marts=args.marts)
    elif args.command == "report":
        reporting.report()


if __name__ == "__main__":
    main()
