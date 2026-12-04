"""Command line entry point.

    python -m ingestion.run extract --start 2024-12-04 --end 2026-12-04   # backfill
    python -m ingestion.run extract --incremental                        # daily run
    python -m ingestion.run load                                         # landing -> bronze
    python -m ingestion.run load --landing data/sample/landing           # offline sample
"""
from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

import duckdb

from . import config
from .bronze import high_watermark, load_landing
from .landing import write_landing_file
from .sources import CityOfMelbourneClient, OpenMeteoClient, date_windows

log = logging.getLogger("ingestion")


def extract(start: date, end: date, settings: config.Settings, with_history: bool = True) -> list[Path]:
    """Pull every source for sensing dates in [start, end) into the landing zone."""
    com = CityOfMelbourneClient(timeout=settings.request_timeout_s, max_retries=settings.max_retries)
    meteo = OpenMeteoClient(timeout=settings.request_timeout_s, max_retries=settings.max_retries)
    url = com.export_url(config.PEDESTRIAN_DATASET)
    written: list[Path] = []

    for lo, hi in date_windows(start, end, settings.hourly_window_days):
        rows = com.hourly_counts(lo, hi)
        written.append(write_landing_file(settings.landing_dir, "pedestrian_hourly", f"{lo}_{hi}", url, rows))
        log.info("hourly %s to %s: %s rows", lo, hi, len(rows))

    if with_history:
        for lo, hi in date_windows(start, end, 90):
            rows = com.sensor_daily_totals(lo, hi)
            written.append(write_landing_file(settings.landing_dir, "pedestrian_sensor_daily", f"{lo}_{hi}", url, rows))
        written.append(write_landing_file(settings.landing_dir, "pedestrian_city_daily", "full_history", url, com.city_daily_totals()))

    written.append(
        write_landing_file(settings.landing_dir, "sensors", "snapshot", com.export_url(config.SENSOR_DATASET), com.sensors())
    )
    # The city wide daily feed always returns the full rolling history, so the
    # weather pull must cover the same span or the join leaves gaps.
    weather_start = min(start, end - timedelta(days=731)) if with_history else start
    weather = meteo.daily_weather(weather_start, end - timedelta(days=1))
    written.append(
        write_landing_file(settings.landing_dir, "weather_daily", f"{weather_start}_{end}", config.OPEN_METEO_URL, weather)
    )
    return written


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="ingestion")
    sub = parser.add_subparsers(dest="cmd", required=True)

    ex = sub.add_parser("extract", help="pull from the public APIs into the landing zone")
    ex.add_argument("--start", type=date.fromisoformat)
    ex.add_argument("--end", type=date.fromisoformat, default=date.today() + timedelta(days=1))
    ex.add_argument("--incremental", action="store_true", help="start from the warehouse high watermark minus the lookback")

    ld = sub.add_parser("load", help="load landing files into bronze")
    ld.add_argument("--landing", type=Path, help="landing folder (defaults to the live one)")

    args = parser.parse_args(argv)
    settings = config.load_settings()

    if args.cmd == "extract":
        if args.incremental:
            settings.warehouse_path.parent.mkdir(parents=True, exist_ok=True)
            with duckdb.connect(str(settings.warehouse_path)) as con:
                hwm = high_watermark(con)
            if hwm is None:
                parser.error("no data in the warehouse yet: run a backfill with --start first")
            start = hwm - timedelta(days=settings.lookback_days)
            files = extract(start, args.end, settings, with_history=False)
        else:
            if not args.start:
                parser.error("--start is required unless --incremental is set")
            files = extract(args.start, args.end, settings)
        log.info("wrote %s landing files", len(files))

    elif args.cmd == "load":
        landing = args.landing or settings.landing_dir
        settings.warehouse_path.parent.mkdir(parents=True, exist_ok=True)
        with duckdb.connect(str(settings.warehouse_path)) as con:
            result = load_landing(con, landing)
        log.info("files loaded=%s skipped=%s rows=%s", result.loaded, result.skipped, result.rows)


if __name__ == "__main__":
    main()
