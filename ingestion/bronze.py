"""Bronze loader: landing files -> DuckDB, driven by a load manifest.

Design choices
* Schema on read: each record is stored as JSON text in `payload`, so an
  upstream schema change can never break the load. Typing happens in dbt
  staging models, where it is tested.
* Exactly once per file: the manifest stores a SHA-256 of every file
  loaded. Re-running the loader is a no-op, and a file that changed on disk
  is detected instead of silently double loaded.
* Count reconciliation: the row count written to bronze must equal the
  record_count in the file envelope, or the whole file is rolled back.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa

from .landing import file_sha256, read_landing_file
from .sources import weather_to_records

log = logging.getLogger(__name__)

SOURCES = (
    "pedestrian_hourly",
    "pedestrian_sensor_daily",
    "pedestrian_city_daily",
    "sensors",
    "weather_daily",
)

DDL = """
create schema if not exists bronze;
create schema if not exists meta;
create table if not exists meta.load_manifest (
    file_path      varchar primary key,
    source         varchar not null,
    sha256         varchar not null,
    record_count   integer not null,
    extracted_at   timestamptz not null,
    loaded_at      timestamptz not null
);
"""


@dataclass
class LoadResult:
    loaded: int = 0
    skipped: int = 0
    rows: int = 0


def ensure_schema(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(DDL)
    for source in SOURCES:
        con.execute(
            f"""
            create table if not exists bronze.{source} (
                payload        json not null,
                _source_file   varchar not null,
                _extracted_at  timestamptz not null,
                _loaded_at     timestamptz not null
            )
            """
        )


def _records_for(envelope: dict) -> list[dict]:
    if envelope["source"] == "weather_daily":
        return weather_to_records(envelope["records"])
    return envelope["records"]


def load_landing(con: duckdb.DuckDBPyConnection, landing_root: Path) -> LoadResult:
    ensure_schema(con)
    result = LoadResult()
    files = sorted(landing_root.glob("*/*.json.gz"))
    for path in files:
        rel = str(path.relative_to(landing_root.parent))
        digest = file_sha256(path)
        seen = con.execute(
            "select sha256 from meta.load_manifest where file_path = ?", [rel]
        ).fetchone()
        if seen:
            if seen[0] != digest:
                raise ValueError(f"Landing file changed after it was loaded: {rel}")
            result.skipped += 1
            continue

        envelope = read_landing_file(path)
        source = envelope["source"]
        if source not in SOURCES:
            raise ValueError(f"Unknown source '{source}' in {rel}")
        records = _records_for(envelope)
        if len(records) != envelope["record_count"]:
            raise ValueError(f"{rel}: envelope says {envelope['record_count']} rows, found {len(records)}")

        loaded_at = datetime.now(timezone.utc)
        batch = pa.table(
            {
                "payload": [json.dumps(r) for r in records],
                "_source_file": [rel] * len(records),
                "_extracted_at": [envelope["extracted_at"]] * len(records),
                "_loaded_at": [loaded_at] * len(records),
            }
        )
        con.execute("begin")
        try:
            if records:
                # Bulk insert through Arrow: ~50x faster than row by row inserts.
                con.register("_batch", batch)
                con.execute(
                    f"insert into bronze.{source} "
                    "select payload::json, _source_file, _extracted_at::timestamptz, _loaded_at from _batch"
                )
                con.unregister("_batch")
            written = con.execute(
                f"select count(*) from bronze.{source} where _source_file = ?", [rel]
            ).fetchone()[0]
            if written != len(records):
                raise ValueError(f"{rel}: wrote {written} rows, expected {len(records)}")
            con.execute(
                "insert into meta.load_manifest values (?, ?, ?, ?, ?, ?)",
                [rel, source, digest, len(records), envelope["extracted_at"], loaded_at],
            )
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
        result.loaded += 1
        result.rows += len(records)
        log.info("loaded %s rows from %s", len(records), rel)
    return result


def high_watermark(con: duckdb.DuckDBPyConnection, source: str = "pedestrian_hourly"):
    """Latest sensing_date already in bronze, used for incremental extracts."""
    ensure_schema(con)
    row = con.execute(
        f"select max(cast(left(payload->>'sensing_date', 10) as date)) from bronze.{source}"
    ).fetchone()
    return row[0] if row else None
