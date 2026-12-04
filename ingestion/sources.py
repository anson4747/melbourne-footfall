"""HTTP clients for the two public sources.

Both clients only *fetch*. They never write files or touch the warehouse,
which keeps them trivial to unit test with a fake session.
"""
from __future__ import annotations

import logging
import time
from datetime import date, timedelta
from typing import Any, Iterator

import requests

from . import config

log = logging.getLogger(__name__)


def date_windows(start: date, end: date, days: int) -> Iterator[tuple[date, date]]:
    """Split [start, end) into half open windows of at most `days` days."""
    if end <= start:
        return
    cursor = start
    step = timedelta(days=days)
    while cursor < end:
        upper = min(cursor + step, end)
        yield cursor, upper
        cursor = upper


class HttpClient:
    def __init__(self, session: requests.Session | None = None, timeout: int = 120, max_retries: int = 4):
        self.session = session or requests.Session()
        self.timeout = timeout
        self.max_retries = max_retries

    def get_json(self, url: str, params: dict[str, Any]) -> Any:
        """GET with exponential backoff on 429 and 5xx responses."""
        for attempt in range(1, self.max_retries + 1):
            resp = self.session.get(url, params=params, timeout=self.timeout)
            if resp.status_code == 200:
                return resp.json()
            retryable = resp.status_code == 429 or resp.status_code >= 500
            if not retryable or attempt == self.max_retries:
                resp.raise_for_status()
            wait = 2 ** attempt
            log.warning("HTTP %s from %s, retry %s in %ss", resp.status_code, url, attempt, wait)
            time.sleep(wait)
        raise RuntimeError("unreachable")


class CityOfMelbourneClient(HttpClient):
    """Pedestrian Counting System on data.melbourne.vic.gov.au.

    Uses the /exports endpoint, which has no row cap (the /records endpoint
    stops at 100 rows per page and 10,000 per query).
    """

    def _export(self, dataset: str, **params: str) -> list[dict]:
        url = f"{config.COM_BASE_URL}/{dataset}/exports/json"
        return self.get_json(url, {k: v for k, v in params.items() if v})

    def export_url(self, dataset: str) -> str:
        return f"{config.COM_BASE_URL}/{dataset}/exports/json"

    def hourly_counts(self, start: date, end: date) -> list[dict]:
        """Raw hourly counts per sensor for sensing_date in [start, end)."""
        return self._export(
            config.PEDESTRIAN_DATASET,
            select="location_id,sensing_date,hourday,direction_1,direction_2,pedestriancount",
            where=f"sensing_date >= date'{start.isoformat()}' and sensing_date < date'{end.isoformat()}'",
        )

    def sensor_daily_totals(self, start: date, end: date) -> list[dict]:
        """Server side daily aggregate per sensor. Used for long history backfills,
        where pulling every hourly row would be wasteful."""
        return self._export(
            config.PEDESTRIAN_DATASET,
            select="location_id,sensing_date,sum(pedestriancount) as t",
            group_by="location_id,sensing_date",
            where=f"sensing_date >= date'{start.isoformat()}' and sensing_date < date'{end.isoformat()}'",
        )

    def city_daily_totals(self) -> list[dict]:
        return self._export(
            config.PEDESTRIAN_DATASET,
            select="sensing_date,sum(pedestriancount) as t,count(distinct location_id) as s",
            group_by="sensing_date",
            order_by="sensing_date",
        )

    def sensors(self) -> list[dict]:
        return self._export(config.SENSOR_DATASET)


class OpenMeteoClient(HttpClient):
    def daily_weather(self, start: date, end_inclusive: date) -> dict:
        return self.get_json(
            config.OPEN_METEO_URL,
            {
                "latitude": config.MELBOURNE_CBD_LAT,
                "longitude": config.MELBOURNE_CBD_LON,
                "start_date": start.isoformat(),
                "end_date": end_inclusive.isoformat(),
                "daily": ",".join(config.WEATHER_DAILY_VARS),
                "timezone": "Australia/Melbourne",
            },
        )


def weather_to_records(payload: dict) -> list[dict]:
    """Open-Meteo returns column arrays; turn them into one record per day."""
    daily = payload["daily"]
    keys = [k for k in daily if k != "time"]
    return [
        {"date": day, **{k: daily[k][i] for k in keys}}
        for i, day in enumerate(daily["time"])
    ]
