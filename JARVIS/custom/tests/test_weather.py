"""Weather tests (mocked httpx, isolated CLI output, no real network)."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import weather


class FakeResponse:
    def __init__(self, data, fail=False):
        self._data = data
        self._fail = fail

    def raise_for_status(self):
        if self._fail:
            raise RuntimeError("HTTP 503")

    def json(self):
        return self._data


@pytest.fixture()
def allow(monkeypatch):
    prompts = []

    def allow_fn(action, item):
        prompts.append((action, item))
        return True

    monkeypatch.setattr(weather, "_ask_permission", allow_fn)
    return prompts


def _fake_api(calls):
    def fake_get(url, params=None, timeout=None):
        calls.append((url, params, timeout))
        if "geocoding" in url:
            return FakeResponse(
                {
                    "results": [
                        {
                            "name": "Chennai",
                            "latitude": 13.08,
                            "longitude": 80.27,
                            "country": "India",
                            "admin1": "Tamil Nadu",
                        }
                    ]
                }
            )
        return FakeResponse(
            {
                "timezone": "Asia/Kolkata",
                "current": {
                    "temperature_2m": 29.4,
                    "apparent_temperature": 32.0,
                    "relative_humidity_2m": 70,
                    "wind_speed_10m": 12.3,
                    "precipitation": 0.0,
                    "weather_code": 2,
                    "time": "2026-12-19T10:00",
                },
                "daily": {
                    "time": ["2026-12-19", "2026-12-20", "2026-12-21"],
                    "temperature_2m_max": [31.0, 30.5, 29.0],
                    "temperature_2m_min": [24.0, 23.5, 23.0],
                    "weather_code": [2, 61, 0],
                },
            }
        )

    return fake_get


def test_weather_description_codes() -> None:
    assert weather.weather_description(0) == "Clear sky"
    assert weather.weather_description("61") == "Slight rain"
    assert "Unknown" in weather.weather_description(999)
    assert "Unknown" in weather.weather_description(None)


def test_configured_city_reads_settings(monkeypatch) -> None:
    monkeypatch.setattr(
        weather, "load_settings", lambda: {"weather": {"city": "  Madurai  "}}
    )
    assert weather.configured_city() == "Madurai"
    monkeypatch.setattr(weather, "load_settings", lambda: {})
    assert weather.configured_city() == ""
    monkeypatch.setattr(weather, "load_settings", lambda: {"weather": "bad"})
    assert weather.configured_city() == ""
    monkeypatch.setattr(weather, "load_settings", lambda: {"weather": {"city": "   "}})
    with pytest.raises(ValueError, match="No city set"):
        weather.resolve_city(None)


def test_get_weather_success_and_permission_prompt(monkeypatch, allow) -> None:
    calls = []
    monkeypatch.setattr(weather.httpx, "get", _fake_api(calls))
    data = weather.get_weather("Chennai", days=2, timeout=4.0)
    assert data["provider"] == "Open-Meteo"
    assert data["city"] == "Chennai" and data["country"] == "India"
    assert data["current"]["temperature"] == 29.4
    assert data["current"]["condition"] == "Partly cloudy"
    assert [row["date"] for row in data["daily"]] == ["2026-12-19", "2026-12-20"]
    assert data["daily"][1]["condition"] == "Slight rain"
    assert len(calls) == 2
    assert calls[0][1]["name"] == "Chennai"
    assert calls[1][1]["forecast_days"] == 2
    assert calls[0][2] == 4.0
    assert len(allow) == 1
    action, item = allow[0]
    assert action == "Fetch weather online"
    assert "Chennai" in item and "Open-Meteo" in item


def test_get_weather_permission_denied(monkeypatch) -> None:
    monkeypatch.setattr(weather, "_ask_permission", lambda action, item: False)
    monkeypatch.setattr(
        weather.httpx, "get", lambda *a, **k: pytest.fail("network should not be called")
    )
    with pytest.raises(PermissionError):
        weather.get_weather("Chennai")


def test_get_weather_validation_and_api_errors(monkeypatch, allow) -> None:
    with pytest.raises(ValueError, match="between 1 and 3"):
        weather.get_weather("Chennai", days=4, ask_permission=False)
    with pytest.raises(ValueError, match="whole number"):
        weather.get_weather("Chennai", days="soon", ask_permission=False)

    monkeypatch.setattr(
        weather.httpx,
        "get",
        lambda url, **kwargs: FakeResponse({"results": []}),
    )
    with pytest.raises(ValueError, match="city not found"):
        weather.get_weather("Nowhere", ask_permission=False)

    monkeypatch.setattr(
        weather.httpx,
        "get",
        lambda url, **kwargs: FakeResponse({}, fail=True),
    )
    with pytest.raises(RuntimeError, match="weather request failed"):
        weather.get_weather("Chennai", ask_permission=False)

    def offline(url, **kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr(weather.httpx, "get", offline)
    with pytest.raises(RuntimeError, match="offline"):
        weather.get_weather("Chennai", ask_permission=False)


def _sample_weather():
    return {
        "provider": "Open-Meteo",
        "city": "Chennai",
        "country": "India",
        "admin1": "Tamil Nadu",
        "current": {
            "temperature": 29.4,
            "feels_like": 32.0,
            "humidity": 70,
            "wind_kmh": 12.3,
            "condition": "Partly cloudy",
        },
        "daily": [
            {"date": "2026-12-19", "high": 31.0, "low": 24.0, "condition": "Partly cloudy"},
            {"date": "2026-12-20", "high": 30.5, "low": 23.5, "condition": "Slight rain"},
        ],
    }


def test_cli_weather_text_and_json(monkeypatch) -> None:
    captured = {}

    def fake_weather(city=None, days=1):
        captured["city"] = city
        captured["days"] = days
        return _sample_weather()

    monkeypatch.setattr(cli.weather_tool, "get_weather", fake_weather)
    runner = CliRunner()
    result = runner.invoke(cli.main, ["weather", "--city", "Chennai", "--days", "2"])
    assert result.exit_code == 0, result.output
    assert captured == {"city": "Chennai", "days": 2}
    assert "Weather for Chennai, Tamil Nadu, India (Open-Meteo):" in result.output
    assert "Now: 29.4 C (feels like 32 C), Partly cloudy" in result.output
    assert "Humidity: 70%  Wind: 12.3 km/h" in result.output
    assert "Today: high 31 C / low 24 C, Partly cloudy" in result.output
    assert "2026-12-20: high 30.5 C / low 23.5 C, Slight rain" in result.output

    result = runner.invoke(cli.main, ["weather", "--city", "Chennai", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["city"] == "Chennai"


def test_cli_weather_cancel_and_errors(monkeypatch) -> None:
    def denied(**kwargs):
        raise PermissionError("Cancelled")

    monkeypatch.setattr(cli.weather_tool, "get_weather", denied)
    result = CliRunner().invoke(cli.main, ["weather", "--city", "Chennai"])
    assert result.exit_code == 0 and "Cancelled." in result.output

    def missing(**kwargs):
        raise ValueError("No city set.")

    monkeypatch.setattr(cli.weather_tool, "get_weather", missing)
    result = CliRunner().invoke(cli.main, ["weather"])
    assert result.exit_code != 0 and "No city set." in result.output
