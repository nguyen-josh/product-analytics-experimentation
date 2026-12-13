"""Run with python -m analytics_lab from the project root."""

import argparse
import logging
from pathlib import Path

from . import ingest, reporting, runs, validation, warehouse
from .simulation import SCENARIOS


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
    sim = commands.add_parser("simulate", help="Run a synthetic experiment")
    sim.add_argument("name", choices=["checkout", "shipping"])
    sim.add_argument("--scenario", choices=SCENARIOS, default="clean")
    sim.add_argument("--seed", type=int)
    sim.add_argument("--customers", type=int)
    lab = commands.add_parser("validate", help="Repeat calibrated trials and score oracle recovery")
    lab.add_argument("--reps", type=int, default=400)
    commands.add_parser("policy", help="Evaluate the multi-arm email targeting policy")
    args = parser.parse_args()
    folder = Path("reports")
    if args.command == "fetch":
        ingest.fetch(Path("data/downloads"))
    elif args.command == "build":
        warehouse.build(ga4=args.ga4, hillstrom=args.hillstrom, marts=args.marts)
    elif args.command == "report":
        reporting.report()
    elif args.command == "policy":
        from .targeting import targeting

        labels, _, customers = warehouse.load()
        reporting.save(
            folder / "policy.json", dict(source=labels["hillstrom.raw"], **targeting(customers))
        )
    elif args.command == "simulate":
        options = {
            k: v for k, v in vars(args).items() if k in ("seed", "customers") and v is not None
        }
        result = runs.run(args.name, args.scenario, **options)
        logging.info("%s %s", result["status"], result["trust"]["issues"] or result["decisions"])
    elif args.command == "validate":
        folder.mkdir(exist_ok=True)
        validation.trial_grid(args.reps).to_csv(folder / "validation.csv", index=False)
        validation.replay(max(2, args.reps // 4)).to_csv(folder / "recovery.csv", index=False)
        reporting.save(
            folder / "calibration.json", validation.planned_check(max(20, round(args.reps * 12.5)))
        )
        runs.sensitivity().to_csv(folder / "sensitivity.csv", index=False)


if __name__ == "__main__":
    main()
