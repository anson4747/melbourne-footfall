"""Central configuration for the ingestion layer.

Everything that a reviewer might want to change (endpoints, chunk sizes,
lookback windows, file locations) lives here so the pipeline code stays
free of magic numbers.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# City of Melbourne open data portal (Opendatasoft Explore API v2.1)
COM_BASE_URL = "https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets"
PEDESTRIAN_DATASET = "pedestrian-counting-system-monthly-counts-per-hour"
SENSOR_DATASET = "pedestrian-counting-system-sensor-locations"

# Open-Meteo historical weather archive (no API key needed)
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
MELBOURNE_CBD_LAT = -37.8136
MELBOURNE_CBD_LON = 144.9631
WEATHER_DAILY_VARS = (
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "wind_speed_10m_max",
)


@dataclass(frozen=True)
class Settings:
    landing_dir: Path
    warehouse_path: Path
    # Hourly exports are pulled in 7 day windows: big enough to be efficient,
    # small enough that one failed request is cheap to retry.
    hourly_window_days: int = 7
    # Sensors upload late and the current day is always partial, so every
    # incremental run re-pulls the last few days and lets the merge fix them.
    lookback_days: int = 3
    request_timeout_s: int = 120
    max_retries: int = 4


def load_settings() -> Settings:
    return Settings(
        landing_dir=Path(os.getenv("FOOTFALL_LANDING_DIR", PROJECT_ROOT / "data" / "landing")),
        warehouse_path=Path(os.getenv("FOOTFALL_WAREHOUSE", PROJECT_ROOT / "data" / "warehouse.duckdb")),
    )
