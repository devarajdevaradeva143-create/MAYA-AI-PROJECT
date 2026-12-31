"""World Explorer loopback service + embedded page tests (offline only)."""

from __future__ import annotations

import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.world_explorer_service import (
    WorldExplorerService,
    create_world_explorer_app,
    find_web_dist,
)


def _make_dist(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "index.html").write_text(
        "<!doctype html><title>Test World Explorer</title><div id='root'>ok</div>",
        encoding="utf-8",
    )
    return root


def _clear_google_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "GOOGLE_MAPS_API_KEY",
        "GOOGLE_GEOCODING_API_KEY",
        "GOOGLE_STREETVIEW_API_KEY",
    ):
        monkeypatch.setenv(name, "")


def test_find_web_dist_honours_override(monkeypatch, tmp_path: Path) -> None:
    dist = _make_dist(tmp_path / "dist")
    monkeypatch.setenv("MAYA_WORLD_EXPLORER_DIR", str(dist))
    assert find_web_dist() == dist.resolve()


def test_world_explorer_app_serves_offline_without_keys(
    monkeypatch, tmp_path: Path
) -> None:
    dist = _make_dist(tmp_path / "dist")
    _clear_google_env(monkeypatch)
    client = TestClient(create_world_explorer_app(dist))

    page = client.get("/")
    assert page.status_code == 200
    assert "Test World Explorer" in page.text

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["maps_key"] is False
    assert health.json()["geocoding_key"] is False
    assert health.json()["streetview_key"] is False

    token = client.get("/api/maps/token")
    assert token.status_code == 503
    assert "GOOGLE_MAPS_API_KEY" in token.json()["detail"]

    session = client.post("/api/maps/session?map_type=satellite")
    assert session.status_code == 503
    assert "GOOGLE_MAPS_API_KEY" in session.json()["detail"]

    geocode = client.get("/api/geocode?q=Paris")
    assert geocode.status_code == 503
    assert "GOOGLE_GEOCODING_API_KEY" in geocode.json()["detail"]

    street = client.get("/api/streetview/check?lat=1.0&lng=2.0")
    assert street.status_code == 503
    assert "GOOGLE_STREETVIEW_API_KEY" in street.json()["detail"]


def test_world_explorer_app_returns_maps_key_when_configured(
    monkeypatch, tmp_path: Path
) -> None:
    dist = _make_dist(tmp_path / "dist")
    _clear_google_env(monkeypatch)
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test-local-key")
    client = TestClient(create_world_explorer_app(dist))

    token = client.get("/api/maps/token")
    assert token.status_code == 200
    assert token.json() == {"mapsApiKey": "test-local-key"}
    assert client.get("/api/health").json()["maps_key"] is True


def test_service_starts_loopback_server_and_stops(tmp_path: Path) -> None:
    dist = _make_dist(tmp_path / "dist")
    service = WorldExplorerService(dist)
    try:
        url = service.start(timeout=10.0)
        assert url.startswith("http://127.0.0.1:")
        assert service.running is True
        assert service.bound_port and service.bound_port > 0

        with urllib.request.urlopen(url + "api/health", timeout=5) as response:
            body = response.read().decode("utf-8")
        assert '"service":"world-explorer-backend"' in body

        with urllib.request.urlopen(url, timeout=5) as response:
            assert "Test World Explorer" in response.read().decode("utf-8")
    finally:
        service.stop()
    assert service.running is False
    assert service.url == ""


def test_service_missing_build_reports_error(tmp_path: Path) -> None:
    service = WorldExplorerService(tmp_path / "missing")
    with pytest.raises(RuntimeError, match="not found"):
        service.start(timeout=5.0)
    assert service.running is False
