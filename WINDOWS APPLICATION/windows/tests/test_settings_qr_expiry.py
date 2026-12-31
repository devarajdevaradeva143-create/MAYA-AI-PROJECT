"""Pairing QR codes must disappear when their 2-minute window ends."""

from __future__ import annotations

import time
from pathlib import Path

from app.settings_repository import SettingsRepository
from app.ui.pages import settings_page
from app.ui.pages.settings_page import (
    QR_BOX_SIZE,
    QR_VISIBLE_SECONDS,
    SettingsPage,
)


class _FakePairing:
    def __init__(self) -> None:
        self._expires_at = 0.0
        self.generated = 0

    def generate_qr(self, host: str, port: int, laptop_name: str) -> dict[str, object]:
        self.generated += 1
        # Very short TTL so the test does not wait two real minutes.
        self._expires_at = time.time() + 0.05
        return {"v": 1, "h": host, "p": port, "t": "test-token", "n": laptop_name}

    def qr_expires_at(self) -> int:
        return int(self._expires_at)


class _FakeServer:
    running = True
    host = "127.0.0.1"
    port = 8420
    bound_port = 8420

    def __init__(self) -> None:
        self.pairing = _FakePairing()


class _FakeP2P:
    def create_offer(self) -> dict[str, object]:
        return {"ok": True, "payload": "maya-p2p-offer-test"}

    def status(self) -> dict[str, object]:
        return {"state": "new", "relay": False, "pending_controls": 0}

    def close(self) -> None:
        pass


def _make_page(qtbot, tmp_path: Path, server: _FakeServer) -> SettingsPage:
    path = tmp_path / "settings.yaml"
    path.write_text("mode: offline\n", encoding="utf-8")
    repo = SettingsRepository(path, tmp_path / "backups")
    page = SettingsPage(
        repo,
        server_factory=lambda: server,
        probe_engine=False,
    )
    qtbot.addWidget(page)
    page.show()
    return page


def _assert_strict_black_and_white(pixmap) -> None:
    image = pixmap.toImage()
    colors = {
        image.pixel(x, y) & 0xFFFFFF
        for y in range(image.height())
        for x in range(image.width())
    }
    assert colors <= {0x000000, 0xFFFFFF}, "QR must use pure black and white only"


def test_qr_ttl_is_two_minutes() -> None:
    assert QR_VISIBLE_SECONDS == 120


def test_server_qr_hides_silently_after_expiry(qtbot, tmp_path: Path) -> None:
    server = _FakeServer()
    page = _make_page(qtbot, tmp_path, server)
    page._select_section("server")

    page._on_server_qr()

    assert server.pairing.generated == 1
    assert page._server_qr_label.isVisible()
    assert page._server_qr_label.pixmap() is not None
    _assert_strict_black_and_white(page._server_qr_label.pixmap())
    assert page._server_qr_label.width() == QR_BOX_SIZE
    assert page._server_qr_label.height() == QR_BOX_SIZE
    assert page._server_qr_label.toolTip()
    assert not page._server_qr_status.isVisible()
    assert page._server_qr_status.text() == ""

    qtbot.waitUntil(lambda: not page._server_qr_label.isVisible(), timeout=2000)

    assert not page._server_qr_timer.isActive()
    assert page._server_qr_label.pixmap().isNull()
    # Expiry is silent: no "expired" message is left on screen.
    assert page._server_qr_status.text() == ""
    assert not page._server_qr_status.isVisible()


def test_p2p_qr_hides_after_expiry(qtbot, tmp_path: Path, monkeypatch) -> None:
    server = _FakeServer()
    page = _make_page(qtbot, tmp_path, server)
    fake_p2p = _FakeP2P()
    monkeypatch.setattr(settings_page, "get_p2p_service", lambda: fake_p2p)
    monkeypatch.setattr(settings_page, "QR_VISIBLE_SECONDS", 0.05)
    page._select_section("p2p")

    page._on_p2p_offer()

    assert page._p2p_qr_label.isVisible()
    assert page._p2p_qr_label.pixmap() is not None
    _assert_strict_black_and_white(page._p2p_qr_label.pixmap())
    assert page._p2p_qr_label.width() == QR_BOX_SIZE
    assert page._p2p_qr_label.height() == QR_BOX_SIZE
    assert not page._p2p_text.isVisible(), "QR-only compact view hides the payload"

    qtbot.waitUntil(lambda: not page._p2p_qr_label.isVisible(), timeout=2000)

    assert not page._p2p_qr_timer.isActive()
    assert page._p2p_qr_label.pixmap().isNull()
    assert page._p2p_text.toPlainText() == ""
    assert not page._p2p_text.isVisible()
