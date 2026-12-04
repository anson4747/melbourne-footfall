import gzip
import json
from pathlib import Path

import duckdb
import pytest

from ingestion.bronze import high_watermark, load_landing
from ingestion.landing import write_landing_file

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample" / "landing"


def _hourly(day, count):
    return [{"location_id": 1, "sensing_date": day, "hourday": 8, "direction_1": count, "direction_2": 0,
             "pedestriancount": count}]


@pytest.fixture
def con():
    c = duckdb.connect(":memory:")
    yield c
    c.close()


def test_loading_twice_is_a_no_op(tmp_path, con):
    landing = tmp_path / "landing"
    write_landing_file(landing, "pedestrian_hourly", "w1", "https://example", _hourly("2026-11-01", 5))
    first = load_landing(con, landing)
    second = load_landing(con, landing)
    assert (first.loaded, first.rows) == (1, 1)
    assert (second.loaded, second.skipped) == (0, 1)
    assert con.execute("select count(*) from bronze.pedestrian_hourly").fetchone()[0] == 1


def test_changed_file_after_load_is_rejected(tmp_path, con):
    landing = tmp_path / "landing"
    path = write_landing_file(landing, "pedestrian_hourly", "w1", "https://example", _hourly("2026-11-01", 5))
    load_landing(con, landing)
    with gzip.open(path, "wt") as fh:  # someone edits an immutable file
        json.dump({"source": "pedestrian_hourly", "record_count": 1, "extracted_at": "2026-01-01T00:00:00+00:00",
                   "records": _hourly("2026-11-01", 999)}, fh)
    with pytest.raises(ValueError, match="changed after it was loaded"):
        load_landing(con, landing)


def test_record_count_mismatch_rolls_back(tmp_path, con):
    landing = tmp_path / "landing" / "pedestrian_hourly"
    landing.mkdir(parents=True)
    with gzip.open(landing / "bad.json.gz", "wt") as fh:
        json.dump({"source": "pedestrian_hourly", "record_count": 5, "extracted_at": "2026-01-01T00:00:00+00:00",
                   "records": _hourly("2026-11-01", 1)}, fh)
    with pytest.raises(ValueError, match="envelope says 5"):
        load_landing(con, landing.parent)
    assert con.execute("select count(*) from meta.load_manifest").fetchone()[0] == 0


def test_late_re_extract_is_kept_for_dedup_downstream(tmp_path, con):
    """A later extract of the same hour lands as a new file; bronze keeps both
    (full audit trail) and the staging model keeps the latest."""
    landing = tmp_path / "landing"
    write_landing_file(landing, "pedestrian_hourly", "w1", "https://example", _hourly("2026-11-01", 5))
    load_landing(con, landing)
    write_landing_file(landing, "pedestrian_hourly", "w1_again", "https://example", _hourly("2026-11-01", 7))
    load_landing(con, landing)
    assert con.execute("select count(*) from bronze.pedestrian_hourly").fetchone()[0] == 2
    assert str(high_watermark(con)) == "2026-11-01"


def test_real_sample_loads_and_reconciles(con):
    result = load_landing(con, SAMPLE)
    assert result.loaded == len(list(SAMPLE.glob("*/*.json.gz")))
    manifest = con.execute("select sum(record_count) from meta.load_manifest").fetchone()[0]
    assert manifest == result.rows > 100_000
