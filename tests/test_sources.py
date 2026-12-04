from datetime import date

import pytest

from ingestion.sources import CityOfMelbourneClient, HttpClient, date_windows, weather_to_records


def test_windows_cover_range_without_gaps_or_overlap():
    windows = list(date_windows(date(2026, 1, 1), date(2026, 1, 20), 7))
    assert windows[0][0] == date(2026, 1, 1)
    assert windows[-1][1] == date(2026, 1, 20)
    for (_, hi), (lo, _) in zip(windows, windows[1:]):
        assert hi == lo  # half open windows touch exactly
    assert [w[1] - w[0] for w in windows][-1].days == 5  # last window is truncated


def test_empty_or_reversed_range_yields_nothing():
    assert list(date_windows(date(2026, 1, 2), date(2026, 1, 2), 7)) == []
    assert list(date_windows(date(2026, 1, 5), date(2026, 1, 2), 7)) == []


def test_weather_columns_become_rows():
    payload = {"daily": {"time": ["2026-01-01", "2026-01-02"], "precipitation_sum": [0.0, 4.2]}}
    assert weather_to_records(payload) == [
        {"date": "2026-01-01", "precipitation_sum": 0.0},
        {"date": "2026-01-02", "precipitation_sum": 4.2},
    ]


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code, self._body = status, body

    def json(self):
        return self._body

    def raise_for_status(self):
        raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.responses.pop(0)


def test_hourly_request_uses_export_endpoint_and_half_open_filter():
    session = FakeSession([FakeResponse(200, [{"location_id": 1}])])
    client = CityOfMelbourneClient(session=session)
    rows = client.hourly_counts(date(2026, 11, 1), date(2026, 11, 8))
    url, params = session.calls[0]
    assert rows == [{"location_id": 1}]
    assert url.endswith("/pedestrian-counting-system-monthly-counts-per-hour/exports/json")
    assert params["where"] == "sensing_date >= date'2026-11-01' and sensing_date < date'2026-11-08'"


def test_retries_on_server_error_then_succeeds(monkeypatch):
    monkeypatch.setattr("ingestion.sources.time.sleep", lambda s: None)
    session = FakeSession([FakeResponse(503), FakeResponse(429), FakeResponse(200, {"ok": True})])
    assert HttpClient(session=session).get_json("https://x", {}) == {"ok": True}
    assert len(session.calls) == 3


def test_client_errors_are_not_retried(monkeypatch):
    monkeypatch.setattr("ingestion.sources.time.sleep", lambda s: None)
    session = FakeSession([FakeResponse(400)])
    with pytest.raises(RuntimeError):
        HttpClient(session=session).get_json("https://x", {})
    assert len(session.calls) == 1
