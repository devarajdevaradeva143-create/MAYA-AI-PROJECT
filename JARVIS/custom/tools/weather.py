"""Weather lookup via Open-Meteo (no API key) - online, permission first.

Only the city name is sent to Open-Meteo's geocoding and forecast APIs;
Maya's memory and local files are never sent. The city comes from ``--city``
or the optional ``weather.city`` key in ``MAYA AI/config/settings.yaml``.
"""

from __future__ import annotations

import threading
from typing import Any

import httpx

from ..config import load_settings

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
PROVIDER = "Open-Meteo"
DEFAULT_DAYS = 1
MAX_DAYS = 3

_GATE = None
_GATE_LOCK = threading.RLock()

_WMO_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def set_permission_gate(fn):
    global _GATE
    with _GATE_LOCK:
        _GATE = fn


def _ask_permission(action: str, item: str) -> bool:
    if _GATE is not None:
        try:
            return bool(_GATE(action, item))
        except Exception:
            return False
    try:
        return input(f"[permission] {action} '{item}'? [y/N]: ").strip().lower() in (
            "y",
            "yes",
            "true",
            "1",
        )
    except Exception:
        return False


def configured_city() -> str:
    """Read optional ``weather.city`` from settings (empty when missing)."""
    try:
        settings = load_settings()
    except Exception:  # pragma: no cover - config must never crash
        return ""
    weather = settings.get("weather") if isinstance(settings, dict) else None
    if isinstance(weather, dict):
        city = weather.get("city")
        if isinstance(city, str) and city.strip():
            return city.strip()[:80]
    return ""


def resolve_city(city: str | None = None) -> str:
    """Use the explicit city, else ``weather.city`` from settings."""
    place = str(city or configured_city()).strip()
    if not place:
        raise ValueError(
            'No city set. Use --city "Chennai" or set weather.city in '
            "MAYA AI/config/settings.yaml."
        )
    return place[:80]


def weather_description(code: Any) -> str:
    """Human-readable WMO weather code description."""
    try:
        number = int(code)
    except (TypeError, ValueError):
        return "Unknown conditions"
    return _WMO_CODES.get(number, f"Unknown conditions (code {number})")


def _get_json(url: str, params: dict[str, Any], timeout: float) -> Any:
    try:
        response = httpx.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        raise RuntimeError(f"weather request failed: {exc}") from exc


def get_weather(
    city: str | None = None,
    days: int = DEFAULT_DAYS,
    ask_permission: bool = True,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Fetch current weather and a short forecast (asks permission first)."""
    place = resolve_city(city)
    try:
        day_count = int(days)
    except (TypeError, ValueError) as exc:
        raise ValueError("days must be a whole number") from exc
    if not 1 <= day_count <= MAX_DAYS:
        raise ValueError(f"days must be between 1 and {MAX_DAYS}")
    if ask_permission and not _ask_permission(
        "Fetch weather online", f"city '{place}' via {PROVIDER}"
    ):
        raise PermissionError("Cancelled")

    geo = _get_json(
        GEO_URL,
        {"name": place, "count": 1, "language": "en", "format": "json"},
        timeout,
    )
    results = geo.get("results") if isinstance(geo, dict) else None
    if not isinstance(results, list) or not results:
        raise ValueError(f"city not found: {place}")
    location = results[0] if isinstance(results[0], dict) else {}
    try:
        latitude = float(location["latitude"])
        longitude = float(location["longitude"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("weather location response was incomplete") from exc

    forecast = _get_json(
        FORECAST_URL,
        {
            "latitude": latitude,
            "longitude": longitude,
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "precipitation,weather_code,wind_speed_10m"
            ),
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "timezone": "auto",
            "forecast_days": day_count,
        },
        timeout,
    )
    if not isinstance(forecast, dict):
        raise RuntimeError("weather response was invalid")
    current_raw = forecast.get("current") if isinstance(forecast.get("current"), dict) else {}
    daily_raw = forecast.get("daily") if isinstance(forecast.get("daily"), dict) else {}

    current_code = current_raw.get("weather_code")
    current = {
        "temperature": current_raw.get("temperature_2m"),
        "feels_like": current_raw.get("apparent_temperature"),
        "humidity": current_raw.get("relative_humidity_2m"),
        "wind_kmh": current_raw.get("wind_speed_10m"),
        "precipitation": current_raw.get("precipitation"),
        "weather_code": current_code,
        "condition": weather_description(current_code),
        "time": current_raw.get("time"),
    }

    times = daily_raw.get("time") if isinstance(daily_raw.get("time"), list) else []
    highs = (
        daily_raw.get("temperature_2m_max")
        if isinstance(daily_raw.get("temperature_2m_max"), list)
        else []
    )
    lows = (
        daily_raw.get("temperature_2m_min")
        if isinstance(daily_raw.get("temperature_2m_min"), list)
        else []
    )
    codes = (
        daily_raw.get("weather_code")
        if isinstance(daily_raw.get("weather_code"), list)
        else []
    )
    daily = []
    for index, day in enumerate(times[:day_count]):
        code = codes[index] if index < len(codes) else None
        daily.append(
            {
                "date": day,
                "high": highs[index] if index < len(highs) else None,
                "low": lows[index] if index < len(lows) else None,
                "weather_code": code,
                "condition": weather_description(code),
            }
        )

    return {
        "provider": PROVIDER,
        "city": str(location.get("name") or place),
        "country": str(location.get("country") or ""),
        "admin1": str(location.get("admin1") or ""),
        "latitude": latitude,
        "longitude": longitude,
        "timezone": str(forecast.get("timezone") or ""),
        "current": current,
        "daily": daily,
        "days": day_count,
    }


__all__ = [
    "GEO_URL",
    "FORECAST_URL",
    "PROVIDER",
    "MAX_DAYS",
    "set_permission_gate",
    "configured_city",
    "resolve_city",
    "weather_description",
    "get_weather",
]
