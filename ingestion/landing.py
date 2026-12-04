"""Landing zone: immutable, compressed, self describing extract files.

Every API response is written exactly as received, wrapped in an envelope
that records where it came from and when. Landing files are never edited;
replaying the warehouse from scratch only needs this folder.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def write_landing_file(landing_dir: Path, source: str, name: str, request_url: str, records: Any) -> Path:
    if isinstance(records, list):
        count = len(records)
    else:  # Open-Meteo style column payload
        count = len(records.get("daily", {}).get("time", []))
    envelope = {
        "source": source,
        "request_url": request_url,
        "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "record_count": count,
        "records": records,
    }
    target_dir = landing_dir / source
    target_dir.mkdir(parents=True, exist_ok=True)
    # Re-extracting the same window gets a new, timestamped file instead of
    # overwriting history. The warehouse dedupes by business key later.
    stamp = envelope["extracted_at"].replace(":", "").replace("-", "")[:15]
    path = target_dir / f"{name}__{stamp}_{uuid.uuid4().hex[:6]}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(envelope, fh, separators=(",", ":"))
    return path


def read_landing_file(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
