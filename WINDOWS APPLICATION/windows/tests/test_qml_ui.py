"""QML shell smoke tests (offscreen, fully fake services)."""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

from app.settings_repository import writable_keys
from app.ui.qml_app import create_qml_app, qml_dir
from app.ui.qml_bridge import PAGE_KEYS, QmlBridge, QmlTheme
from app.ui.widgets.glass import asset_path

PAGE_FILES = {
    "chat": "pages/ChatPage.qml",
    "voice": "pages/VoicePage.qml",
    "monitor": "pages/MonitorPage.qml",
    "world_explorer": "pages/WorldExplorerPage.qml",
    "phone_remote": "pages/PhoneRemotePage.qml",
    "teacher": "pages/TeacherPage.qml",
    "security": "pages/SecurityPage.qml",
    "settings": "pages/SettingsPage.qml",
}


# `qapp` comes from pytest-qt (session-scoped) so the QML tests share the same
# QApplication as the classic widgets tests.


def drain(app: QApplication, seconds: float = 0.05) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)


def wait_until(app: QApplication, predicate: Any, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return bool(predicate())


class MemoryRepository:
    """In-memory stand-in for `SettingsRepository` (never touches settings.yaml)."""

    def __init__(self) -> None:
        self.path = Path("C:/tmp/maya-settings.yaml")
        self.data: dict[str, Any] = {key: None for key in writable_keys()}
        self.data.update(
            {
                "ui.theme": "dark",
                "ui.window_width": 1280,
                "ui.window_height": 820,
                "ui.close_to_tray": True,
                "ui.minimize_to_tray": False,
                "ui.start_minimized": False,
                "ui.confirm_destructive": True,
                "engine.enabled": True,
                "engine.host": "http://localhost:13305",
                "engine.model": "maya-4b-GGUF",
                "engine.hardware": "auto",
                "engine.npu_model": "",
                "engine.temperature": 0.7,
                "engine.max_tokens": 512,
                "engine.timeout": 60,
                "wake.enabled": False,
                "wake.name": "Maya",
                "wake.reply": "Yes da?",
                "voice.tts.engine": "auto",
                "voice.tts.volume": 80,
                "cloud.enabled": True,
                "cloud.system_prompt": "",
                "server.enabled": True,
                "server.auto_start": False,
                "server.host": "0.0.0.0",
                "server.port": 8420,
                "server.pin_ttl_seconds": 120,
                "server.qr_ttl_seconds": 120,
                "permissions.read": "ask",
                "permissions.edit": "ask",
                "permissions.delete": "ask",
                "permissions.important": "ask",
                "permissions.shell": "ask",
                "security.watchdog.idle_lock_minutes": 0,
                "security.watchdog.max_session_minutes": 0,
                "security.watchdog.voice_check_minutes": 0,
                "phone_remote.enabled": True,
                "phone_remote.host": "",
                "bluetooth_remote.enabled": False,
                "p2p.enabled": False,
                "server.wan.enabled": False,
            }
        )
        self.updates: list[dict[str, Any]] = []

    def get(self, key: str, default: Any = None) -> Any:
        value = self.data.get(key, default)
        return default if value is None else value

    def update(self, changes: dict[str, Any]) -> None:
        self.updates.append(dict(changes))
        self.data.update(changes)


class FakeEngine:
    def __init__(self) -> None:
        self.model = "maya-4b-GGUF"
        self.health_calls = 0
        self.health_payload: dict[str, Any] = {"ok": True, "model": "maya-4b-GGUF"}

    def health(self) -> dict[str, Any]:
        self.health_calls += 1
        return dict(self.health_payload)


class FakeChat:
    persona = "maya"
    persona_label = "Maya"
    model = "maya-4b-GGUF"
    engine_enabled = True

    def __init__(self, repo: MemoryRepository, engine: FakeEngine) -> None:
        self.engine = engine
        self._repo = repo
        self.cloud_configured = False
        self.was_cancelled = False
        self.sent: list[str] = []
        self._messages: list[dict[str, str]] = []

    @property
    def cloud_enabled(self) -> bool:
        return bool(self._repo.data.get("cloud.enabled", True))

    @property
    def cloud_available(self) -> bool:
        return bool(self.cloud_configured and self.cloud_enabled)

    def messages(self) -> list[dict[str, str]]:
        return list(self._messages)

    def stream(self, text: str):
        self.sent.append(text)
        self._messages.append({"role": "user", "content": text})
        yield from ("Vanakkam ", "da!")

    def stream_cloud(self, text: str):
        self.sent.append(f"cloud:{text}")
        yield "Cloud reply"

    def cancel(self) -> None:
        self.was_cancelled = True

    def new_chat(self) -> None:
        self._messages.clear()

    def set_persona(self, key: str) -> None:
        self.persona = key
        self.persona_label = key.title()


class FakeCloud:
    def __init__(self) -> None:
        self.saved: list[str] = []
        self.result: dict[str, Any] = {"ok": True}

    def save_api_key(self, key: str) -> dict[str, Any]:
        self.saved.append(key)
        return dict(self.result)


class FakeVoice:
    listen_seconds = 5
    is_speaking = False

    def __init__(self) -> None:
        self.spoken: list[str] = []

    def status(self) -> dict[str, Any]:
        return {
            "stt": {"available": True, "engine": "vosk"},
            "tts": {"available": True, "engine": "kuyil"},
        }

    def listen_once(self, seconds: int = 5, lang: str = "en") -> str:
        return "vanakkam"

    def speak(self, text: str, lang: str = "english", engine: str = "auto") -> None:
        self.spoken.append(text)

    def stop_speaking(self) -> None:
        pass


class FakeWake:
    def __init__(self) -> None:
        self.started = 0
        self.stopped = 0

    def status(self) -> dict[str, Any]:
        return {"listening": False, "name": False, "clap": False}

    def start_name_wake(self) -> None:
        self.started += 1

    def stop(self) -> None:
        self.stopped += 1


class FakeWorldExplorer:
    def __init__(self) -> None:
        self.running = False
        self.url = ""
        self.last_error = "test offline"
        self.start_calls = 0

    def start(self) -> None:
        self.start_calls += 1
        raise RuntimeError(self.last_error)


class FakeMonitor:
    def __init__(self) -> None:
        self.snapshot_data: dict[str, Any] = {
            "ts": 1760100000,
            "cpu": {"percent": 12.5, "cores": 8, "freq_mhz": 3200},
            "ram": {"total_gb": 15.3, "used_gb": 7.1, "percent": 46.4},
            "gpu": {"name": "AMD Radeon 840M", "percent": None},
            "npu": {"name": "AMD XDNA", "tops": 50, "percent": None},
            "battery": {"percent": 82, "plugged": True, "seconds_left": None},
            "temps": {"cpu_c": 48.0},
            "disks": [
                {"mount": "C:\\", "total_gb": 476.0, "used_gb": 210.0, "percent": 44.1}
            ],
            "network": {"down_mbps": 1.25, "up_mbps": 0.4, "adapter": "Wi-Fi"},
            "uptime_s": 12345,
            "phone_devices": [
                {
                    "name": "Test Phone",
                    "battery_percent": 80,
                    "storage_used_percent": 40,
                    "ram_used_percent": 55,
                    "cpu_percent": 31,
                }
            ],
        }

    def snapshot(self) -> dict[str, Any]:
        return dict(self.snapshot_data)


class FakeTeacher:
    def __init__(self) -> None:
        self.generated: list[tuple[str, str, str]] = []
        self.checked: list[str] = []
        self.reset_calls = 0
        self.attempts = 0

    def progress(self) -> dict[str, Any]:
        return {
            "totals": {"attempts": self.attempts, "correct": 1},
            "streak": 1,
            "best_streak": 1,
            "completed": 1,
            "total_lessons": 10,
        }

    def generate_lesson(self, topic: str, level: str, lesson_type: str = "mixed") -> dict[str, Any]:
        self.generated.append((topic, level, lesson_type))
        return {
            "id": f"lesson-{len(self.generated)}",
            "topic": topic,
            "level": level,
            "prompt": "What is the plural of 'child'?",
            "explanation": "Children is an irregular plural.",
            "source": "local",
        }

    def check_answer(self, lesson: dict[str, Any], answer: str) -> dict[str, Any]:
        self.checked.append(answer)
        self.attempts += 1
        return {"correct": answer.strip().lower() == "children", "feedback": "Good try!"}

    def reset_progress(self) -> None:
        self.reset_calls += 1


class FakeSecurity:
    def __init__(self) -> None:
        self.pin = False
        self.locked = False
        self.alert_items: list[dict[str, str]] = []
        self.voiceprint = False
        self.face = False
        self.ready: dict[str, Any] = {"ready": True, "reasons": []}

    def pin_is_set(self) -> bool:
        return self.pin

    def session_locked(self) -> bool:
        return self.locked

    def alerts(self) -> list[dict[str, str]]:
        return list(self.alert_items)

    def voiceprint_enrolled(self) -> bool:
        return self.voiceprint

    def face_available(self) -> bool:
        return self.face

    def voice_enroll_ready(self) -> dict[str, Any]:
        return dict(self.ready)

    def set_pin(self, pin: str, old: str | None = None) -> str:
        self.pin = True
        return "PIN set."

    def verify_pin(self, pin: str) -> str:
        if pin == "1234":
            self.locked = False
            return "Unlocked."
        return "Wrong PIN."

    def lock(self) -> str:
        if not self.pin:
            return "No PIN set — cannot lock."
        self.locked = True
        return "Locked."

    def face_verify(self) -> dict[str, Any]:
        return {"ok": False, "error": "not available"}

    def open_face_settings(self) -> dict[str, Any]:
        return {"ok": True}

    def voice_reset(self) -> dict[str, Any]:
        self.voiceprint = False
        return {"ok": True}


class FakeTokenStore:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []
        self.revoked: list[str] = []

    def list_active(self) -> list[dict[str, Any]]:
        return list(self.items)

    def revoke(self, device_id: str) -> bool:
        self.revoked.append(device_id)
        self.items = [item for item in self.items if item.get("device_id") != device_id]
        return True


def _make_shell(qapp: QApplication) -> SimpleNamespace:
    repo = MemoryRepository()
    engine = FakeEngine()
    chat = FakeChat(repo, engine)
    cloud = FakeCloud()
    voice = FakeVoice()
    wake = FakeWake()
    monitor = FakeMonitor()
    teacher = FakeTeacher()
    security = FakeSecurity()
    tokens = FakeTokenStore()
    world_explorer = FakeWorldExplorer()
    bridge = QmlBridge(
        repository=repo,
        theme=QmlTheme("dark"),
        chat=chat,
        engine=engine,
        cloud=cloud,
        voice=voice,
        wake=wake,
        monitor=monitor,
        teacher=teacher,
        security=security,
        token_store=tokens,
        world_explorer=world_explorer,
    )
    qml_engine = QQmlApplicationEngine()
    errors: list[str] = []
    qml_engine.warnings.connect(lambda items: errors.extend(str(item.toString()) for item in items))
    controller = create_qml_app(bridge=bridge, engine=qml_engine)
    window = controller.window()
    assert window is not None
    window.resize(1360, 860)
    drain(qapp, 0.08)
    return SimpleNamespace(
        bridge=bridge,
        repo=repo,
        engine=engine,
        chat=chat,
        cloud=cloud,
        voice=voice,
        wake=wake,
        monitor=monitor,
        teacher=teacher,
        security=security,
        tokens=tokens,
        world_explorer=world_explorer,
        controller=controller,
        window=window,
        qml_engine=qml_engine,
        errors=errors,
    )


@pytest.fixture
def shell(qapp):
    state = _make_shell(qapp)
    yield state
    try:
        state.controller.shutdown()
        state.window.hide()
    except Exception:  # noqa: BLE001 - teardown must never mask a test result
        pass
    drain(qapp, 0.03)


def test_classic_ui_flag_parsing() -> None:
    from app.main import parse_args

    assert parse_args([]).classic_ui is False
    assert parse_args(["--classic-ui"]).classic_ui is True


def test_qml_sources_present() -> None:
    root = qml_dir()
    assert (root / "main.qml").is_file()
    for relative in PAGE_FILES.values():
        assert (root / relative).is_file(), relative
    assert set(PAGE_FILES) == set(PAGE_KEYS)


def test_qml_theme_neon_tokens_dark_and_light(qapp) -> None:
    theme = QmlTheme("dark")
    assert theme.dark is True
    assert theme.resolved == "dark"
    assert theme.background.name().lower() == "#050d22"
    assert theme.primary.name().lower() == "#25d6ff"
    assert theme.onPrimary.lightness() < 80  # dark ink on the bright cyan primary
    assert theme.glass.alpha() < 255  # translucent glass, not an opaque fill
    assert theme.white.name().lower() == "#ffffff"

    theme.set_mode("light")
    assert theme.dark is False
    assert theme.resolved == "light"
    assert theme.background.lightness() > 200
    assert theme.primary.lightness() < 150
    assert theme.onPrimary.lightness() > 200  # white ink on the deeper blue
    assert theme.glass.alpha() < 255

    for token in (
        "backgroundDeep",
        "cyan",
        "blue",
        "violet",
        "online",
        "white",
        "glass",
        "glassStrong",
        "glassSoft",
        "glassBorder",
        "glassBorderStrong",
        "field",
        "sidebar",
        "glow",
        "glowSoft",
        "shadow",
    ):
        color = getattr(theme, token)
        assert isinstance(color, QColor) and color.isValid(), token

    theme.set_mode("system")
    assert theme.mode == "system"
    assert theme.resolved in {"dark", "light"}
    assert theme.refresh() is None


def test_qml_background_asset_bundled(qapp) -> None:
    path = asset_path("bg_maya.png")
    assert path.is_file()
    image = QImage(str(path))
    assert not image.isNull()
    assert image.width() >= 1280 and image.height() >= 720
    main_text = (qml_dir() / "main.qml").read_text(encoding="utf-8")
    assert "ui/assets/bg_maya.png" in main_text
    spec = (Path(__file__).resolve().parents[1] / "mayaai.spec").read_text(encoding="utf-8")
    assert '"app", "ui", "assets"' in spec


def test_qml_shell_loads_and_each_page_renders(shell, qapp) -> None:
    window = shell.window
    assert window.title() == "Maya AI"
    assert window.width() >= 1
    assert window.height() >= 1
    assert shell.controller.source.name == "main.qml"

    for page in PAGE_KEYS:
        shell.bridge.navigate(page)
        assert wait_until(qapp, lambda p=page: True, timeout=0.2)
        drain(qapp, 0.12)
        assert shell.bridge.page == page
    assert shell.errors == []


def test_qml_header_top_bar_sources() -> None:
    from app.ui.qml_bridge import MayaGlyphProvider
    from app.ui.widgets.glyphs import GLYPH_NAMES

    main_text = (qml_dir() / "main.qml").read_text(encoding="utf-8")
    header_area = main_text.split('objectName: "headerArea"', 1)[1].split(
        "// pages (with optional per-page wallpaper", 1
    )[0]
    chat_header = header_area.split('objectName: "chatHeaderBar"', 1)[1].split(
        'objectName: "standardHeaderBar"', 1
    )[0]
    standard_header = header_area.split('objectName: "standardHeaderBar"', 1)[1]

    # Chat-only gate: the mockup bar shows only on the default Chat page;
    # every other page keeps the existing header.
    assert 'readonly property bool onChat: bridge.page === "chat"' in header_area
    assert "visible: headerArea.onChat" in chat_header
    assert "visible: !headerArea.onChat" in standard_header

    # Chat mockup top bar (Screenshot 2027-01-01 032721.png): NeonLogo +
    # MAYA AI wordmark, no avatar, no subtitle, no theme toggle.
    assert "NeonLogo" in chat_header
    assert 'objectName: "chatHeaderLogo"' in chat_header
    assert "avatarSource" not in chat_header
    assert "maya_avatar" not in chat_header
    assert "Your Intelligent Assistant" not in chat_header
    assert 'text: "MAYA"' in chat_header
    assert 'text: "AI"' in chat_header
    assert chat_header.index('text: "MAYA"') < chat_header.index('text: "AI"')
    assert "cycleTheme" not in chat_header
    assert "themeArea" not in chat_header
    assert 'bridge.navigate("settings")' not in chat_header

    # Chat quick menu gear: personas, new chat and chat lock.
    assert 'objectName: "chatSettingsButton"' in chat_header
    assert 'name: "gear"' in chat_header
    assert 'objectName: "chatMenuPopup"' in chat_header
    assert 'text: "Maya"' in chat_header
    assert 'text: "English Teacher"' in chat_header
    assert 'text: "New Chat"' in chat_header
    assert 'text: "Chat Lock"' in chat_header
    assert 'bridge.setPersona("maya")' in chat_header
    assert 'bridge.setPersona("teacher")' in chat_header
    assert "bridge.newChat()" in chat_header
    assert "bridge.lockNow()" in chat_header

    # Live status, Wi-Fi glyph, thin vertical divider and split date/time.
    assert "appWindow.statusLabel" in chat_header
    assert "bridge.statusState" in chat_header
    assert "wifi" in GLYPH_NAMES
    assert 'name: "wifi"' in chat_header
    assert 'objectName: "chatHeaderStatusDot"' in chat_header
    assert 'objectName: "chatHeaderDivider"' in chat_header
    assert 'objectName: "chatHeaderDate"' in chat_header
    assert 'objectName: "chatHeaderTime"' in chat_header
    assert '"ddd, dd MMM yyyy"' in chat_header
    assert '"hh:mm AP"' in chat_header

    # Other pages keep the existing header: subtitle, theme toggle, gear.
    assert "NeonLogo" in standard_header
    assert 'text: "Your Intelligent Assistant"' in standard_header
    assert 'objectName: "standardThemeButton"' in standard_header
    assert "appWindow.cycleTheme()" in standard_header
    assert 'objectName: "standardSettingsButton"' in standard_header
    assert 'bridge.navigate("settings")' in standard_header
    assert '"ddd, dd MMM yyyy · hh:mm AP"' in standard_header

    # No round-avatar header or leftover mockup buttons anywhere.
    assert "headerAvatar" not in main_text
    assert "headerThemeButton" not in main_text
    assert "headerSettingsButton" not in main_text

    # Sidebar and Chat page content stay intact.
    assert 'objectName: "mayaAvatarImage"' in main_text
    assert "bridge.navItems" in main_text
    chat_text = (qml_dir() / "pages" / "ChatPage.qml").read_text(encoding="utf-8")
    assert 'text: "Vanakkam da! Naan Maya."' in chat_text
    assert 'placeholderText: "Type your message...' in chat_text

    # The new wifi glyph paints visible pixels through the QML provider.
    provider = MayaGlyphProvider(lambda _token: "#25d6ff")
    image = provider.requestImage("wifi__cyan", None, None)
    assert not image.isNull()
    assert image.width() == 48 and image.height() == 48
    opaque = sum(
        1
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 0
    )
    assert opaque > 40


def test_qml_header_top_bar_chat_only_live_and_controls(shell, qapp) -> None:
    from PySide6.QtCore import QDate, QPointF, Qt
    from PySide6.QtGui import QColor
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from app.ui.qml_bridge import QmlTheme

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def color_name(value: Any) -> str:
        return QColor(value).name().lower()

    def click_item(item: QQuickItem) -> None:
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        window_h = shell.window.height()
        if 16 > center.y() or center.y() > window_h - 16:
            node = item.parentItem()
            while node is not None:
                if (node.property("contentY") is not None
                        and node.property("contentHeight") is not None):
                    scroll_y = float(node.property("contentY"))
                    node.setProperty(
                        "contentY",
                        max(0.0, scroll_y + center.y() - window_h / 2),
                    )
                    drain(qapp, 0.12)
                    break
                node = node.parentItem()
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(
            shell.window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.toPoint(),
        )
        drain(qapp, 0.12)

    shell.bridge.navigate("chat")
    drain(qapp, 0.12)
    content = shell.window.contentItem()

    chat_bar = find_item(content, "chatHeaderBar")
    standard_bar = find_item(content, "standardHeaderBar")
    rule = find_item(content, "chatHeaderRule")
    assert chat_bar is not None and standard_bar is not None and rule is not None
    assert chat_bar.isVisible() is True
    assert rule.isVisible() is True
    assert standard_bar.isVisible() is False

    # Chat top bar: NeonLogo (not the anime avatar) + MAYA AI wordmark.
    logo = find_item(content, "chatHeaderLogo")
    assert logo is not None
    assert float(logo.property("size")) == 42.0
    assert find_item(content, "headerAvatar") is None
    assert find_item(content, "headerAvatarImage") is None
    maya_label = find_item(content, "chatHeaderWordmarkMaya")
    ai_label = find_item(content, "chatHeaderWordmarkAi")
    dark = QmlTheme("dark")
    assert maya_label is not None and ai_label is not None
    assert maya_label.property("text") == "MAYA"
    assert ai_label.property("text") == "AI"
    assert color_name(maya_label.property("color")) == dark.text.name().lower()
    assert color_name(ai_label.property("color")) == dark.cyan.name().lower()
    # Clean bar: no theme/gear controls on the Chat page header.
    assert find_item(content, "standardThemeButton").isVisible() is False
    assert find_item(content, "standardSettingsButton").isVisible() is False

    # Live status from bridge.statusState on the chat bar.
    status_label = find_item(content, "chatHeaderStatusLabel")
    status_dot = find_item(content, "chatHeaderStatusDot")
    wifi = find_item(content, "chatHeaderWifiIcon")
    assert status_label is not None and status_dot is not None and wifi is not None
    assert wifi.property("name") == "wifi"
    assert find_item(content, "chatHeaderDivider") is not None
    shell.bridge._set_status("Local ready", "ok")
    drain(qapp, 0.08)
    assert status_label.property("text") == "Online"
    assert color_name(status_label.property("color")) == dark.text.name().lower()
    assert color_name(status_dot.property("color")) == dark.success.name().lower()
    shell.bridge._set_status("Engine offline", "error")
    drain(qapp, 0.08)
    assert status_label.property("text") == "Offline"
    assert color_name(status_dot.property("color")) == dark.error.name().lower()
    shell.bridge._set_status("Connecting", "warn")
    drain(qapp, 0.08)
    assert status_label.property("text") == "Connecting"
    assert color_name(status_dot.property("color")) == dark.warning.name().lower()

    # Live clock bound to appWindow.now (mockup: "Wed, 29 Oct 2025", "10:24 PM").
    header_date = find_item(content, "chatHeaderDate")
    header_time = find_item(content, "chatHeaderTime")
    assert header_date is not None and header_time is not None
    date_value = str(header_date.property("text"))
    time_value = str(header_time.property("text"))
    assert str(QDate.currentDate().year()) in date_value
    assert re.search(r"\d{4}$", date_value), date_value
    assert re.match(r"^\d{2}:\d{2}\s+\S+$", time_value), time_value

    # Every non-chat page keeps the existing normal header and layout.
    for page in (
        "voice",
        "monitor",
        "world_explorer",
        "phone_remote",
        "teacher",
        "security",
        "settings",
    ):
        shell.bridge.navigate(page)
        drain(qapp, 0.08)
        assert chat_bar.isVisible() is False, page
        assert rule.isVisible() is False, page
        assert standard_bar.isVisible() is True, page

    # Existing header controls/status stay live on those pages.
    shell.bridge.navigate("voice")
    drain(qapp, 0.10)
    standard_label = find_item(content, "standardStatusLabel")
    standard_dot = find_item(content, "standardStatusDot")
    standard_date = find_item(content, "standardDate")
    assert standard_label is not None and standard_dot is not None
    assert standard_date is not None
    assert standard_label.property("text") == "Connecting"
    assert color_name(standard_label.property("color")) == dark.warning.name().lower()
    assert color_name(standard_dot.property("color")) == dark.warning.name().lower()
    assert str(QDate.currentDate().year()) in str(standard_date.property("text"))

    # Theme cycle button still works on non-chat pages; the chat bar follows
    # light/dark tokens when we return to Chat.
    theme_button = find_item(content, "standardThemeButton")
    assert theme_button is not None
    assert shell.bridge.themeMode == "dark"
    click_item(theme_button)
    assert shell.bridge.themeMode == "light"
    light = QmlTheme("light")
    assert color_name(ai_label.property("color")) == light.cyan.name().lower()
    assert color_name(maya_label.property("color")) == light.text.name().lower()
    shell.bridge.navigate("chat")
    drain(qapp, 0.10)
    assert chat_bar.isVisible() is True
    assert standard_bar.isVisible() is False
    assert color_name(ai_label.property("color")) == light.cyan.name().lower()
    assert color_name(maya_label.property("color")) == light.text.name().lower()
    shell.bridge.navigate("voice")
    drain(qapp, 0.08)
    click_item(theme_button)
    assert shell.bridge.themeMode == "system"
    click_item(theme_button)
    assert shell.bridge.themeMode == "dark"

    # Gear still opens Settings from non-chat pages.
    gear_button = find_item(content, "standardSettingsButton")
    assert gear_button is not None
    click_item(gear_button)
    assert shell.bridge.page == "settings"
    assert chat_bar.isVisible() is False
    assert standard_bar.isVisible() is True

    # Sidebar Settings stays reachable from the Chat page (no fake controls
    # added to the clean Chat header).
    shell.bridge.navigate("chat")
    drain(qapp, 0.10)
    assert chat_bar.isVisible() is True
    settings_labels: list[QQuickItem] = []

    def collect_visible_settings(item: QQuickItem) -> None:
        try:
            if item.property("text") == "Settings" and item.isVisible():
                settings_labels.append(item)
        except Exception:  # noqa: BLE001 - items without a text property
            pass
        for child in item.childItems():
            collect_visible_settings(child)

    collect_visible_settings(content)
    assert settings_labels, "sidebar Settings label missing on the Chat page"
    click_item(settings_labels[0])
    assert shell.bridge.page == "settings"
    assert chat_bar.isVisible() is False
    assert shell.errors == []


def test_qml_settings_classic_format_sources() -> None:
    from app.ui.widgets.glyphs import GLYPH_NAMES

    text = (qml_dir() / "pages" / "SettingsPage.qml").read_text(encoding="utf-8")
    card = qml_dir() / "components" / "SettingsCard.qml"
    assert card.is_file()
    assert "arrow-left" in GLYPH_NAMES
    assert 'name: "arrow-left"' in text
    assert 'text: "Settings"' in text
    assert "Search settings" not in text
    assert "‹ Settings" not in text and 'text: "Back"' not in text
    for category in (
        "Appearance",
        "Wallpaper",
        "Startup & tray",
        "AI engine",
        "Voice & wake",
        "Cloud AI",
        "Permissions & auto-lock",
        "Phone server & connections",
        "About",
    ):
        assert category in text, category
    for key in (
        "ui.theme",
        "ui.close_to_tray",
        "ui.minimize_to_tray",
        "ui.start_minimized",
        "engine.enabled",
        "engine.host",
        "engine.model",
        "engine.hardware",
        "engine.npu_model",
        "engine.temperature",
        "engine.max_tokens",
        "wake.enabled",
        "wake.name",
        "wake.reply",
        "voice.tts.engine",
        "voice.tts.volume",
        "cloud.enabled",
        "permissions.read",
        "permissions.edit",
        "permissions.delete",
        "permissions.shell",
        "security.watchdog.idle_lock_minutes",
        "security.watchdog.max_session_minutes",
        "server.enabled",
        "server.auto_start",
        "server.host",
        "server.port",
        "server.pin_ttl_seconds",
        "server.qr_ttl_seconds",
        "phone_remote.enabled",
        "bluetooth_remote.enabled",
        "p2p.enabled",
    ):
        assert f'settingKey: "{key}"' in text, key
    assert "cloud.system_prompt" in text
    assert "saveCloudKey(" in text
    assert 'objectName: "settingsPairingPin"' in text
    assert 'objectName: "settingsPairingQr"' in text
    assert 'objectName: "settingsPairingStatus"' in text
    assert "bridge.ensurePairingReady()" in text
    assert "bridge.pairingPin" in text
    assert "bridge.pairingQrSource" in text
    assert "bridge.generatePairingPin()" in text
    assert "bridge.generatePairingQr()" in text
    assert "bridge.startServer()" in text
    assert "bridge.stopServer()" in text
    assert "Maya DP" in text
    assert "chooseAvatar(" in text
    assert "resetAvatar(" in text
    assert "Your DP" in text
    assert "chooseUserAvatar(" in text
    assert "resetUserAvatar(" in text
    assert "Wallpaper" in text
    assert "chooseWallpaper(" in text
    assert "resetWallpaper(" in text
    assert "Default blue-neon backdrop" in text
    assert "Custom wallpaper" in text
    assert "Default backdrop" in text
    crop_dialog = qml_dir() / "components" / "AvatarCropDialog.qml"
    assert crop_dialog.is_file()
    assert "AvatarCropDialog" in (qml_dir() / "main.qml").read_text(encoding="utf-8")
    wallpaper_crop_dialog = qml_dir() / "components" / "WallpaperCropDialog.qml"
    assert wallpaper_crop_dialog.is_file()
    assert "WallpaperCropDialog" in (qml_dir() / "main.qml").read_text(encoding="utf-8")
    assert "wallpaperOrderCrop" in text
    assert "Image.PreserveAspectFit" in text

    # Mobile-style home rows: every row (and group header) carries a valid glyph.
    home_text = text.split("readonly property var homeGroups:", 1)[1].split(
        "function tokenColor", 1
    )[0]
    home_icons = re.findall(r'"icon"\s*:\s*"([^"]+)"', home_text)
    assert len(home_icons) >= 39
    for icon in home_icons:
        assert icon in GLYPH_NAMES, icon
    row_objects = re.findall(r'\{[^{}]*"detail"\s*:[^{}]*\}', home_text)
    assert len(row_objects) == 41
    for row_object in row_objects:
        assert '"icon"' in row_object, row_object

    # Detail header tile + mobile-style option cards with icons.
    assert 'objectName: "settingsDetailIcon"' in text
    assert "settingsDetailIconGlyph" in text
    assert text.count("optionIcons:") >= 7
    assert text.count("optionDescriptions:") >= 7
    choice = (qml_dir() / "components" / "SettingChoice.qml").read_text(encoding="utf-8")
    assert "optionIcons" in choice
    assert "optionDescriptions" in choice
    assert 'objectName: "settingsChoice_"' in choice
    assert "MouseArea" in choice
    assert "bridge.saveSettings" in choice
    assert 'text: root.displayLabel(root.value) + "  ›"' not in choice


def test_qml_settings_home_detail_and_arrow_back(shell, qapp) -> None:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    content = shell.window.contentItem()
    page = find_item(content, "settingsPage")
    assert page is not None
    assert page.property("detailKey") == ""
    home = find_item(page, "settingsHome")
    detail = find_item(page, "settingsDetail")
    assert home is not None and detail is not None
    assert home.property("visible") is True
    assert detail.property("visible") is False

    row = find_item(home, "settingsRow_appearance_0")
    assert row is not None
    center = row.mapToScene(QPointF(row.width() / 2, row.height() / 2))
    QTest.mouseClick(
        shell.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        center.toPoint(),
    )
    drain(qapp, 0.12)
    assert page.property("detailKey") == "appearance"
    assert home.property("visible") is False
    assert detail.property("visible") is True

    back = find_item(detail, "settingsBack")
    assert back is not None
    center = back.mapToScene(QPointF(back.width() / 2, back.height() / 2))
    QTest.mouseClick(
        shell.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        center.toPoint(),
    )
    drain(qapp, 0.12)
    assert page.property("detailKey") == ""
    assert home.property("visible") is True
    assert detail.property("visible") is False
    assert shell.errors == []


def test_qml_settings_home_shows_four_top_rows_without_appearance_root(
    shell, qapp
) -> None:
    from PySide6.QtQuick import QQuickItem

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def collect_nav_rows(root: QQuickItem) -> list[QQuickItem]:
        rows: list[QQuickItem] = []
        try:
            is_nav_row = root.property("showDivider") is not None
        except Exception:  # noqa: BLE001 - items without a showDivider property
            is_nav_row = False
        if is_nav_row:
            rows.append(root)
        for child in root.childItems():
            rows.extend(collect_nav_rows(child))
        return rows

    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "settingsPage")
    assert page is not None
    home = find_item(page, "settingsHome")
    assert home is not None

    appearance_card = find_item(home, "settingsCard_appearance")
    assert appearance_card is not None
    appearance_rows = collect_nav_rows(appearance_card)
    assert [row.objectName() for row in appearance_rows] == [
        "settingsRow_appearance_0",
        "settingsRow_user_avatar_1",
        "settingsRow_avatar_2",
        "settingsCard_wallpaper",
    ]
    assert [row.property("title") for row in appearance_rows] == [
        "Theme",
        "Your DP",
        "Maya DP",
        "Wallpaper",
    ]
    assert [row.property("showDivider") for row in appearance_rows] == [
        True,
        True,
        True,
        False,
    ]
    assert "Appearance" not in [row.property("title") for row in appearance_rows]
    assert shell.errors == []


def test_qml_settings_choice_cards_select_and_persist(shell, qapp) -> None:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def click_item(item: QQuickItem) -> None:
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        window_h = shell.window.height()
        if 16 > center.y() or center.y() > window_h - 16:
            node = item.parentItem()
            while node is not None:
                if (node.property("contentY") is not None
                        and node.property("contentHeight") is not None):
                    scroll_y = float(node.property("contentY"))
                    node.setProperty(
                        "contentY",
                        max(0.0, scroll_y + center.y() - window_h / 2),
                    )
                    drain(qapp, 0.12)
                    break
                node = node.parentItem()
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(
            shell.window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.toPoint(),
        )
        drain(qapp, 0.12)

    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "settingsPage")
    assert page is not None
    row = find_item(page, "settingsRow_appearance_0")
    assert row is not None
    click_item(row)
    assert page.property("detailKey") == "appearance"

    detail_icon = find_item(page, "settingsDetailIconGlyph")
    assert detail_icon is not None
    assert detail_icon.property("name") == "palette"

    cards = {}
    for option in ("dark", "light", "system"):
        card = find_item(page, f"settingsChoice_ui.theme_{option}")
        assert card is not None, option
        assert card.width() > 0 and card.height() > 0, option
        cards[option] = card
    assert bool(cards["dark"].property("selected")) is True
    assert bool(cards["system"].property("selected")) is False

    # Picking an option saves immediately and moves the selected state.
    click_item(cards["system"])
    assert shell.bridge.settingsData["ui.theme"] == "system"
    assert shell.repo.data["ui.theme"] == "system"
    assert shell.bridge.themeMode == "system"
    assert bool(cards["system"].property("selected")) is True
    assert bool(cards["dark"].property("selected")) is False
    assert bool(cards["light"].property("selected")) is False

    # Picking another option flips the selection back.
    click_item(cards["dark"])
    assert shell.bridge.settingsData["ui.theme"] == "dark"
    assert shell.repo.data["ui.theme"] == "dark"
    assert bool(cards["dark"].property("selected")) is True
    assert bool(cards["system"].property("selected")) is False
    assert shell.errors == []


def test_qml_chat_page_streams_reply(shell, qapp) -> None:
    shell.bridge.navigate("chat")
    drain(qapp, 0.05)
    shell.bridge.sendMessage("Eppadi irukka?")
    assert wait_until(
        qapp,
        lambda: not shell.bridge.chatBusy and len(shell.bridge.chatMessages) == 2,
    )
    drain(qapp, 0.08)
    messages = shell.bridge.chatMessages
    assert messages[0]["role"] == "user"
    assert messages[0]["text"] == "Eppadi irukka?"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["text"] == "Vanakkam da!"
    assert shell.chat.sent == ["Eppadi irukka?"]
    assert shell.errors == []


def test_qml_teacher_lesson_and_answer(shell, qapp) -> None:
    shell.bridge.navigate("teacher")
    drain(qapp, 0.05)
    shell.bridge.generateLesson("Grammar", "Beginner", "mixed")
    assert wait_until(
        qapp,
        lambda: not shell.bridge.teacherBusy
        and shell.bridge.teacherLesson.get("prompt") == "What is the plural of 'child'?",
    )
    drain(qapp, 0.08)
    shell.bridge.submitTeacherAnswer("children")
    drain(qapp, 0.05)
    assert shell.bridge.teacherResult.get("correct") is True
    assert shell.teacher.checked == ["children"]
    assert shell.errors == []


def test_qml_world_explorer_starts_server_and_shows_error(shell, qapp) -> None:
    shell.bridge.navigate("world_explorer")
    assert wait_until(qapp, lambda: shell.world_explorer.start_calls == 1)
    assert wait_until(qapp, lambda: not shell.bridge.worldExplorerBusy)
    drain(qapp, 0.08)
    assert shell.bridge.worldExplorerUrl == ""
    assert "test offline" in shell.bridge.worldExplorerError
    assert shell.errors == []


def test_qml_monitor_snapshot_renders(shell, qapp) -> None:
    shell.bridge.navigate("monitor")
    assert wait_until(qapp, lambda: shell.bridge.monitorUpdatedAt > 0)
    drain(qapp, 0.12)
    snapshot = shell.bridge.monitorSnapshot
    assert snapshot["cpu"]["percent"] == 12.5
    assert snapshot["ram"]["percent"] == 46.4
    assert snapshot["phone_devices"][0]["name"] == "Test Phone"
    assert shell.errors == []


def test_qml_monitor_page_dashboard_with_npu(shell, qapp) -> None:
    from PySide6.QtQuick import QQuickItem

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    shell.bridge.navigate("monitor")
    assert wait_until(qapp, lambda: shell.bridge.monitorUpdatedAt > 0)
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "monitorPage")
    assert page is not None
    assert shell.bridge.hostName
    assert shell.bridge.cpuName

    def qml_value(value: Any) -> Any:
        return value.toVariant() if hasattr(value, "toVariant") else value

    cards = {card["key"]: card for card in qml_value(page.property("cards"))}
    assert list(cards) == ["cpu", "ram", "storage", "gpu", "npu", "net"]
    assert "NPU" in cards["npu"]["title"]
    assert "AMD XDNA" in cards["npu"]["title"]
    # Missing NPU / GPU counters show an em dash, never an invented %.
    assert cards["npu"]["value"] == "—"
    assert "50 TOPS" in cards["npu"]["detail"]
    assert "usage N/A" in cards["npu"]["detail"]
    assert cards["gpu"]["value"] == "—"
    assert cards["cpu"]["value"] == "13%"
    assert "8 cores" in cards["cpu"]["detail"]
    assert "3.2 GHz" in cards["cpu"]["detail"]
    assert "48°C" in cards["cpu"]["detail"]
    assert "C:" in cards["storage"]["title"]
    assert "476.0 GB" in cards["storage"]["title"]
    assert "NETWORK" in cards["net"]["title"]

    band = page.property("bandText")
    assert "RAM" in band and "NPU" in band and "50 TOPS" in band
    status = page.property("statusLine")
    assert "System Status: Stable" in status
    assert "Battery (82%) / AC Connected" in status
    assert "Poll Rate: 2.0s" in status

    assert list(qml_value(page.property("cpuHistory"))) == [12.5]
    assert list(qml_value(page.property("npuHistory"))) == [None]
    assert [item["value"] for item in qml_value(page.property("legendItems"))] == [
        "13%",
        "46%",
        "44%",
        "—",
        "—",
        "1.25 Mbps",
    ]

    # When the driver starts exposing a real NPU %, the card and NPU chart
    # series pick it up (no fake placeholder values).
    snap = shell.monitor.snapshot_data
    snap["ts"] += 2
    snap["npu"]["percent"] = 37.5
    shell.bridge.refreshMonitor()
    assert wait_until(
        qapp,
        lambda: any(
            card["value"] == "38%" for card in qml_value(page.property("cards"))
        ),
    )
    drain(qapp, 0.08)
    cards = {card["key"]: card for card in qml_value(page.property("cards"))}
    assert cards["npu"]["value"] == "38%"
    assert "50 TOPS" in cards["npu"]["detail"]
    assert "usage N/A" not in cards["npu"]["detail"]
    assert list(qml_value(page.property("npuHistory"))) == [None, 37.5]
    assert shell.errors == []


def test_qml_monitor_laptop_first_then_scrollable_phone_box(
    shell, qapp
) -> None:
    from PySide6.QtCore import QPointF
    from PySide6.QtQuick import QQuickItem

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def walk(root: QQuickItem):
        yield root
        for child in root.childItems():
            yield from walk(child)

    def qml_value(value: Any) -> Any:
        return value.toVariant() if hasattr(value, "toVariant") else value

    shell.bridge.navigate("monitor")
    assert wait_until(qapp, lambda: shell.bridge.monitorUpdatedAt > 0)
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "monitorPage")
    panel = find_item(shell.window.contentItem(), "monitorPhonePanel")
    assert page is not None and panel is not None
    assert bool(panel.property("visible")) is True

    history = qml_value(page.property("phoneHistory"))
    assert history["Test Phone"]["battery"] == [80]
    assert history["Test Phone"]["ram"] == [55]
    assert history["Test Phone"]["storage"] == [40]
    assert history["Test Phone"]["cpu"] == [31]

    texts = [
        item.property("text")
        for item in walk(panel)
        if isinstance(item.property("text"), str)
    ]
    assert "Test Phone" in texts
    assert "80%" in texts
    assert "55%" in texts
    assert "40%" in texts
    assert "31%" in texts
    assert "CPU 31%" in texts
    assert "PAIRED PHONES" in texts

    # Laptop telemetry comes first (live cards -> unified chart -> disks);
    # the paired-phone panel follows as the second section, above the footer.
    def text_item(prefix: str) -> QQuickItem | None:
        for item in walk(page):
            text = str(item.property("text") or "")
            if text.startswith(prefix):
                return item
        return None

    chart_title = text_item("UNIFIED REAL-TIME")
    disks_title = text_item("DISKS")
    footer_label = text_item("System Status")
    assert chart_title is not None and disks_title is not None and footer_label is not None
    chart_y = chart_title.mapToScene(QPointF(0, 0)).y()
    disks_y = disks_title.mapToScene(QPointF(0, 0)).y()
    panel_y = panel.mapToScene(QPointF(0, 0)).y()
    footer_y = footer_label.mapToScene(QPointF(0, 0)).y()
    assert chart_y < disks_y < panel_y < footer_y

    # Spacious scrollable dashboard: laptop sections keep full size and the
    # phone box sits below them, reachable by scrolling (content is taller
    # than the viewport).
    scroll = next(
        item for item in walk(page) if "ScrollView" in item.metaObject().className()
    )
    content = qml_value(scroll.property("contentHeight"))
    available = qml_value(scroll.property("availableHeight"))
    assert content > available
    scroll_top = scroll.mapToScene(QPointF(0, 0)).y()
    viewport_bottom = scroll_top + scroll.height()
    panel_bottom = panel.mapToScene(QPointF(0, 0)).y() + panel.height()
    assert panel_bottom <= scroll_top + content
    assert panel_bottom > viewport_bottom

    # A fresh phone report appends a history sample and updates the tiles.
    snap = shell.monitor.snapshot_data
    snap["ts"] += 2
    snap["phone_devices"][0]["battery_percent"] = 75
    shell.bridge.refreshMonitor()
    assert wait_until(
        qapp,
        lambda: qml_value(page.property("phoneHistory"))["Test Phone"]["battery"]
        == [80, 75],
    )
    drain(qapp, 0.08)
    texts = [
        item.property("text")
        for item in walk(panel)
        if isinstance(item.property("text"), str)
    ]
    assert "75%" in texts

    # No paired phones -> the panel hides again.
    snap.pop("phone_devices")
    snap["ts"] += 2
    shell.bridge.refreshMonitor()
    assert wait_until(qapp, lambda: bool(panel.property("visible")) is False)
    assert shell.errors == []


def test_qml_voice_log_and_controls(shell, qapp) -> None:
    shell.bridge.navigate("voice")
    drain(qapp, 0.08)
    shell.bridge._on_voice_heard("Vanakkam Maya")
    shell.bridge._on_voice_reply("Vanakkam da!")
    shell.bridge._on_voice_system("Voice note")
    drain(qapp, 0.08)
    assert len(shell.bridge.voiceLog) == 3
    shell.bridge.setVoiceLanguage("ta")
    shell.bridge.setVoiceVolume(60)
    shell.bridge.setWakeMode(True)
    drain(qapp, 0.08)
    assert shell.bridge.voiceLanguage == "ta"
    assert shell.bridge.voiceVolume == 60
    assert shell.repo.data["voice.tts.volume"] == 60
    assert shell.wake.started >= 1
    shell.bridge.setWakeMode(False)
    shell.bridge.clearVoiceLog()
    drain(qapp, 0.05)
    assert shell.bridge.voiceLog == []
    assert shell.errors == []


def test_bridge_prefill_chat_opens_chat_with_draft(shell, qapp) -> None:
    shell.bridge.navigate("voice")
    drain(qapp, 0.05)
    assert shell.bridge.page == "voice"

    shell.bridge.prefillChat("Explain graph theory")
    assert shell.bridge.page == "chat"
    assert shell.bridge.chatDraft == "Explain graph theory"
    # ChatPage consumes the draft into its composer and clears the hand-over.
    assert wait_until(qapp, lambda: shell.bridge.chatDraft == "", timeout=1.5)
    drain(qapp, 0.08)
    assert shell.bridge.page == "chat"
    assert shell.bridge.chatDraft == ""
    assert shell.errors == []

    # Blank drafts are ignored and do not navigate.
    shell.bridge.navigate("voice")
    drain(qapp, 0.05)
    shell.bridge.prefillChat("   ")
    assert shell.bridge.page == "voice"
    assert shell.bridge.chatDraft == ""


def test_qml_sidebar_avatar_asset_bundled(qapp) -> None:
    path = asset_path("maya_avatar.png")
    assert path.is_file()
    image = QImage(str(path))
    assert not image.isNull()
    assert image.width() == image.height() and image.width() >= 128
    assert image.hasAlphaChannel()
    # Rounded avatar art is pre-masked with transparent corners.
    assert image.pixelColor(0, 0).alpha() == 0
    assert image.pixelColor(image.width() // 2, image.height() // 2).alpha() > 200
    main_text = (qml_dir() / "main.qml").read_text(encoding="utf-8")
    assert "ui/assets/maya_avatar.png" in main_text
    assert "bridge.avatarSource" in main_text
    assert "width: 88" in main_text
    assert "Always with you" in main_text


def test_qml_avatar_larger_custom_from_settings(
    shell, qapp, tmp_path, monkeypatch
) -> None:
    from PySide6.QtCore import QPointF, Qt, QUrl
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from app import paths

    monkeypatch.setattr(paths, "data_root", lambda: tmp_path)

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def url_text(value: Any) -> str:
        return value.toString() if hasattr(value, "toString") else str(value)

    # Default avatar comes from the bundled asset and the sidebar photo is big.
    default_url = QUrl(shell.bridge.avatarSource)
    assert default_url.isLocalFile()
    assert Path(default_url.toLocalFile()).name == "maya_avatar.png"
    assert shell.bridge.avatarCustom is False

    shell.bridge.navigate("settings")
    drain(qapp, 0.10)
    page = find_item(shell.window.contentItem(), "settingsPage")
    assert page is not None
    home = find_item(page, "settingsHome")
    row = find_item(home, "settingsRow_avatar_2")
    assert row is not None
    center = row.mapToScene(QPointF(row.width() / 2, row.height() / 2))
    QTest.mouseClick(
        shell.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        center.toPoint(),
    )
    drain(qapp, 0.10)
    assert page.property("detailKey") == "avatar"
    preview = find_item(page, "avatarPreview")
    assert preview is not None
    sidebar_avatar = find_item(shell.window.contentItem(), "mayaAvatarImage")
    assert sidebar_avatar is not None
    assert sidebar_avatar.width() >= 88

    # Bad files are rejected without touching the current photo.
    bad = tmp_path / "not-an-image.txt"
    bad.write_text("hello", encoding="utf-8")
    assert shell.bridge.applyAvatarFile(str(bad)) is False
    assert shell.bridge.avatarCustom is False

    # A real photo opens the crop dialog; left half red, right half blue so
    # the saved centre pixel proves which crop area was chosen.
    source = tmp_path / "photo.png"
    image = QImage(160, 100, QImage.Format.Format_ARGB32)
    image.fill(QColor("#2e9bff"))
    painter = QPainter(image)
    painter.fillRect(0, 0, 80, 100, QColor("#e53935"))
    painter.end()
    assert image.save(str(source))

    calls: dict[str, bool] = {}

    def fake_dialog(*_args: Any, **_kwargs: Any) -> tuple[str, str]:
        calls["called"] = True
        return str(source), "Images (*.png *.jpg)"

    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        staticmethod(fake_dialog),
    )

    def click_item(item: QQuickItem) -> None:
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        window_h = shell.window.height()
        if 16 > center.y() or center.y() > window_h - 16:
            node = item.parentItem()
            while node is not None:
                if (node.property("contentY") is not None
                        and node.property("contentHeight") is not None):
                    scroll_y = float(node.property("contentY"))
                    node.setProperty(
                        "contentY",
                        max(0.0, scroll_y + center.y() - window_h / 2),
                    )
                    drain(qapp, 0.12)
                    break
                node = node.parentItem()
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(
            shell.window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.toPoint(),
        )
        drain(qapp, 0.12)

    shell.bridge.chooseAvatar()
    drain(qapp, 0.12)
    assert calls.get("called") is True
    assert shell.bridge.avatarCropActive is True
    assert shell.bridge.avatarCustom is False
    assert shell.bridge.avatarSource == default_url.toString()
    dialog = find_item(shell.window.contentItem(), "avatarCropDialog")
    assert dialog is not None
    assert dialog.property("visible") is True
    crop_preview = find_item(dialog, "avatarCropImage")
    assert crop_preview is not None
    crop_url = QUrl(shell.bridge.avatarCropSource)
    assert crop_url.isLocalFile()
    crop_preview_path = Path(crop_url.toLocalFile())
    assert crop_preview_path.is_file()
    assert crop_preview_path.parent == tmp_path / "avatar"
    assert url_text(crop_preview.property("source")) == crop_url.toString()

    # Cancel closes the crop step and removes the preview file.
    cancel_btn = find_item(dialog, "avatarCropCancel")
    assert cancel_btn is not None
    click_item(cancel_btn)
    assert shell.bridge.avatarCropActive is False
    assert dialog.property("visible") is False
    assert shell.bridge.avatarCustom is False
    assert not crop_preview_path.exists()

    # Choose again, move/zoom the crop into the red left half and save.
    shell.bridge.chooseAvatar()
    drain(qapp, 0.12)
    assert shell.bridge.avatarCropActive is True
    dialog = find_item(shell.window.contentItem(), "avatarCropDialog")
    assert dialog is not None and dialog.property("visible") is True
    dialog.setProperty("zoom", 2.0)
    dialog.setProperty("centerX", 0.25)
    dialog.setProperty("centerY", 0.5)
    drain(qapp, 0.05)
    save_btn = find_item(dialog, "avatarCropSave")
    assert save_btn is not None
    click_item(save_btn)
    assert shell.bridge.avatarCropActive is False
    assert dialog.property("visible") is False
    assert shell.bridge.avatarCustom is True
    saved_url = QUrl(shell.bridge.avatarSource)
    saved_path = Path(saved_url.toLocalFile())
    assert saved_path.is_file()
    assert saved_path.parent == tmp_path / "avatar"
    assert shell.repo.data["ui.avatar_path"] == str(saved_path)
    saved_image = QImage(str(saved_path))
    assert saved_image.width() == 512 and saved_image.height() == 512
    assert saved_image.hasAlphaChannel()
    assert saved_image.pixelColor(0, 0).alpha() == 0
    center_pixel = saved_image.pixelColor(256, 256)
    assert center_pixel.alpha() > 200
    assert center_pixel.red() > 180 and center_pixel.blue() < 120
    assert not list((tmp_path / "avatar").glob("avatar_crop_preview_*.png"))
    assert url_text(preview.property("source")) == saved_url.toString()
    assert url_text(sidebar_avatar.property("source")) == saved_url.toString()

    # Reset returns to the bundled photo and removes the custom copy.
    shell.bridge.resetAvatar()
    drain(qapp, 0.12)
    assert shell.bridge.avatarCustom is False
    assert shell.repo.data["ui.avatar_path"] == ""
    assert not saved_path.exists()
    assert shell.bridge.avatarSource == default_url.toString()
    assert shell.errors == []


def test_qml_user_dp_select_crop_chat_and_reset(
    shell, qapp, tmp_path, monkeypatch
) -> None:
    from PySide6.QtCore import QPointF, Qt, QUrl
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from app import paths

    monkeypatch.setattr(paths, "data_root", lambda: tmp_path)

    assert "ui.user_avatar_path" in set(writable_keys())
    assert shell.bridge.userAvatarSource == ""
    assert shell.bridge.userAvatarCustom is False

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def url_text(value: Any) -> str:
        return value.toString() if hasattr(value, "toString") else str(value)

    def click_item(item: QQuickItem) -> None:
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        window_h = shell.window.height()
        if 16 > center.y() or center.y() > window_h - 16:
            node = item.parentItem()
            while node is not None:
                if (node.property("contentY") is not None
                        and node.property("contentHeight") is not None):
                    scroll_y = float(node.property("contentY"))
                    node.setProperty(
                        "contentY",
                        max(0.0, scroll_y + center.y() - window_h / 2),
                    )
                    drain(qapp, 0.12)
                    break
                node = node.parentItem()
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(
            shell.window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.toPoint(),
        )
        drain(qapp, 0.12)

    # A Maya custom DP already set must stay untouched by user DP changes.
    maya_source = tmp_path / "maya.png"
    maya_image = QImage(120, 120, QImage.Format.Format_ARGB32)
    maya_image.fill(QColor("#22aa66"))
    assert maya_image.save(str(maya_source))
    assert shell.bridge.applyAvatarFile(str(maya_source)) is True
    maya_saved = Path(QUrl(shell.bridge.avatarSource).toLocalFile())
    assert shell.bridge.avatarCustom is True
    assert maya_saved.is_file()

    # Settings → Appearance exposes a "Your DP" detail with a default icon.
    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    content = shell.window.contentItem()
    page = find_item(content, "settingsPage")
    assert page is not None
    home = find_item(page, "settingsHome")
    row = find_item(home, "settingsRow_user_avatar_1")
    assert row is not None
    click_item(row)
    assert page.property("detailKey") == "user_avatar"
    preview = find_item(page, "userAvatarPreview")
    assert preview is not None
    assert url_text(preview.property("source")) == ""
    reset_btn = find_item(page, "userAvatarReset")
    assert reset_btn is not None and bool(reset_btn.property("enabled")) is False

    # Bad files are rejected and do not affect either photo.
    bad = tmp_path / "not-an-image.png"
    bad.write_bytes(b"hello")
    assert shell.bridge.applyUserAvatarFile(str(bad)) is False
    assert shell.bridge.userAvatarCustom is False
    assert shell.bridge.avatarCustom is True

    # Red/blue split photo so the saved centre pixel proves the crop.
    source = tmp_path / "user-photo.png"
    image = QImage(160, 100, QImage.Format.Format_ARGB32)
    image.fill(QColor("#2e9bff"))
    painter = QPainter(image)
    painter.fillRect(0, 0, 80, 100, QColor("#e53935"))
    painter.end()
    assert image.save(str(source))

    def fake_dialog(*_args: Any, **_kwargs: Any) -> tuple[str, str]:
        return str(source), "Images (*.png *.jpg)"

    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        staticmethod(fake_dialog),
    )

    shell.bridge.chooseUserAvatar()
    drain(qapp, 0.12)
    assert shell.bridge.avatarCropActive is True
    assert shell.bridge.avatarCropTarget == "user"
    assert shell.bridge.userAvatarCustom is False
    assert shell.bridge.userAvatarSource == ""
    dialog = find_item(content, "avatarCropDialog")
    assert dialog is not None and bool(dialog.property("visible")) is True
    title = find_item(dialog, "avatarCropTitle")
    assert title is not None and title.property("text") == "Crop your DP"
    crop_preview_path = Path(QUrl(shell.bridge.avatarCropSource).toLocalFile())
    assert crop_preview_path.is_file()
    assert crop_preview_path.parent == tmp_path / "avatar"

    cancel_btn = find_item(dialog, "avatarCropCancel")
    assert cancel_btn is not None
    click_item(cancel_btn)
    assert shell.bridge.avatarCropActive is False
    assert dialog.property("visible") is False
    assert not crop_preview_path.exists()
    assert shell.bridge.userAvatarCustom is False
    assert shell.bridge.avatarCropTarget == "maya"

    # Choose again, crop the left red half and save.
    shell.bridge.chooseUserAvatar()
    drain(qapp, 0.12)
    assert shell.bridge.avatarCropActive is True
    dialog = find_item(content, "avatarCropDialog")
    assert dialog is not None and bool(dialog.property("visible")) is True
    dialog.setProperty("zoom", 2.0)
    dialog.setProperty("centerX", 0.25)
    dialog.setProperty("centerY", 0.5)
    drain(qapp, 0.05)
    save_btn = find_item(dialog, "avatarCropSave")
    assert save_btn is not None
    click_item(save_btn)
    assert shell.bridge.avatarCropActive is False
    assert dialog.property("visible") is False
    assert shell.bridge.userAvatarCustom is True
    user_url = QUrl(shell.bridge.userAvatarSource)
    user_saved = Path(user_url.toLocalFile())
    assert user_saved.is_file()
    assert user_saved.parent == tmp_path / "avatar"
    assert user_saved.name.startswith("user_avatar_")
    assert shell.repo.data["ui.user_avatar_path"] == str(user_saved)
    saved_image = QImage(str(user_saved))
    assert saved_image.width() == 512 and saved_image.height() == 512
    assert saved_image.hasAlphaChannel()
    assert saved_image.pixelColor(0, 0).alpha() == 0
    center_pixel = saved_image.pixelColor(256, 256)
    assert center_pixel.alpha() > 200
    assert center_pixel.red() > 180 and center_pixel.blue() < 120
    assert not list((tmp_path / "avatar").glob("avatar_crop_preview_*.png"))
    assert url_text(preview.property("source")) == user_url.toString()
    assert bool(reset_btn.property("enabled")) is True

    # Maya DP is completely separate from the user DP.
    assert shell.repo.data["ui.avatar_path"] == str(maya_saved)
    assert Path(QUrl(shell.bridge.avatarSource).toLocalFile()) == maya_saved
    assert maya_saved.is_file()

    # User messages in Chat show the user DP instead of the fallback glyph.
    shell.bridge.navigate("chat")
    drain(qapp, 0.10)
    shell.bridge.sendMessage("Eppadi irukka?")
    assert wait_until(
        qapp,
        lambda: not shell.bridge.chatBusy and len(shell.bridge.chatMessages) == 2,
    )
    drain(qapp, 0.12)
    avatar_image = find_item(shell.window.contentItem(), "chatUserAvatarImage")
    assert avatar_image is not None
    assert url_text(avatar_image.property("source")) == user_url.toString()
    assert wait_until(qapp, lambda: bool(avatar_image.property("visible")))
    glyph = find_item(shell.window.contentItem(), "chatUserFallbackGlyph")
    assert glyph is not None
    assert bool(glyph.property("visible")) is False

    # Reset restores the default glyph, removes only the user copy and
    # leaves Maya's DP untouched.
    shell.bridge.resetUserAvatar()
    drain(qapp, 0.12)
    assert shell.bridge.userAvatarCustom is False
    assert shell.bridge.userAvatarSource == ""
    assert shell.repo.data["ui.user_avatar_path"] == ""
    assert not user_saved.exists()
    assert maya_saved.is_file()
    assert shell.bridge.avatarCustom is True
    assert url_text(avatar_image.property("source")) == ""
    assert wait_until(qapp, lambda: bool(glyph.property("visible")))
    assert shell.errors == []


def test_qml_wallpaper_targets_and_schema() -> None:
    from app.ui.qml_bridge import (
        WALLPAPER_PAGE_KEYS,
        WALLPAPER_SETTING_KEYS,
        WALLPAPER_TARGETS,
    )

    expected = (
        "chat",
        "voice",
        "monitor",
        "phone_remote",
        "teacher",
        "security",
        "settings",
    )
    assert WALLPAPER_PAGE_KEYS == expected
    assert tuple(key for key, _label in WALLPAPER_TARGETS) == expected
    assert "world_explorer" not in WALLPAPER_PAGE_KEYS
    assert "World Explorer" not in [label for _key, label in WALLPAPER_TARGETS]

    keys = set(writable_keys())
    assert sorted(key for key in keys if key.startswith("ui.wallpaper_")) == sorted(
        f"ui.wallpaper_{page}" for page in expected
    )
    for page in expected:
        assert WALLPAPER_SETTING_KEYS[page] == f"ui.wallpaper_{page}"
        assert f"ui.wallpaper_{page}" in keys
    assert "ui.wallpaper_world_explorer" not in keys

    text = (qml_dir() / "pages" / "SettingsPage.qml").read_text(encoding="utf-8")
    assert '"title": "Wallpaper"' in text
    wallpaper_section = text.split('"title": "Wallpaper"', 1)[1].split(
        '"title": "Startup & tray"', 1
    )[0]
    assert wallpaper_section.count('"detail": "wallpaper_') == 7
    assert "world_explorer" not in wallpaper_section.lower()
    for page, label in (
        ("chat", "Chat"),
        ("voice", "Voice"),
        ("monitor", "Monitoring"),
        ("phone_remote", "Phone Remote"),
        ("teacher", "English Teacher"),
        ("security", "Security"),
        ("settings", "Settings"),
    ):
        assert f'"detail": "wallpaper_{page}"' in wallpaper_section
        assert f'"title": "{label}"' in wallpaper_section, label
    assert "wallpaper_world_explorer" not in text
    assert "chooseWallpaper(" in text
    assert "resetWallpaper(" in text
    assert "Custom wallpaper" in text
    assert "Default backdrop" in text


def test_bridge_wallpaper_apply_and_reset_all_targets(
    shell, qapp, tmp_path, monkeypatch
) -> None:
    from PySide6.QtCore import QUrl

    from app import paths
    from app.ui.qml_bridge import WALLPAPER_PAGE_KEYS, WALLPAPER_SETTING_KEYS

    monkeypatch.setattr(paths, "data_root", lambda: tmp_path)
    source = tmp_path / "holiday.png"
    image = QImage(200, 120, QImage.Format.Format_ARGB32)
    image.fill(QColor("#123456"))
    assert image.save(str(source))
    original = source.read_bytes()

    toasts: list[tuple[str, str]] = []
    shell.bridge.toast.connect(lambda message, kind: toasts.append((message, kind)))

    bad = tmp_path / "broken.png"
    bad.write_bytes(b"not an image")
    assert shell.bridge.applyWallpaperFile("chat", str(bad)) is False
    assert toasts[-1] == ("Could not read that image", "error")
    assert shell.bridge.applyWallpaperFile("chat", str(tmp_path / "missing.png")) is False
    assert toasts[-1] == ("Could not read that image", "error")
    assert shell.bridge.applyWallpaperFile("world_explorer", str(source)) is False
    assert toasts[-1][1] == "warn"
    assert shell.bridge.applyWallpaperFile("chat", "") is False
    assert toasts[-1][1] == "warn"
    assert shell.bridge.wallpaperCustom == {key: False for key in WALLPAPER_PAGE_KEYS}
    assert shell.bridge.wallpaperSources == {key: "" for key in WALLPAPER_PAGE_KEYS}

    stored_paths: dict[str, Path] = {}
    for page in WALLPAPER_PAGE_KEYS:
        assert shell.bridge.applyWallpaperFile(page, str(source)) is True
        stored = Path(QUrl(shell.bridge.wallpaperSources[page]).toLocalFile())
        assert stored.is_file()
        assert stored.parent == tmp_path / "wallpapers"
        assert stored.name.startswith(f"{page}_")
        assert stored.read_bytes() == original
        assert shell.repo.data[WALLPAPER_SETTING_KEYS[page]] == str(stored)
        assert shell.bridge.wallpaperCustom[page] is True
        stored_paths[page] = stored
        assert toasts[-1][1] == "ok"
    assert source.is_file() and source.read_bytes() == original

    old_chat = stored_paths["chat"]
    assert shell.bridge.applyWallpaperFile("chat", str(source)) is True
    new_chat = Path(QUrl(shell.bridge.wallpaperSources["chat"]).toLocalFile())
    assert new_chat != old_chat and new_chat.is_file()
    assert not old_chat.exists()
    stored_paths["chat"] = new_chat

    for page in WALLPAPER_PAGE_KEYS:
        stored = stored_paths[page]
        assert shell.bridge.resetWallpaper(page) is True
        assert shell.bridge.wallpaperCustom[page] is False
        assert shell.bridge.wallpaperSources[page] == ""
        assert shell.repo.data[WALLPAPER_SETTING_KEYS[page]] == ""
        assert not stored.exists()
    assert source.is_file() and source.read_bytes() == original
    assert shell.bridge.wallpaperCustom == {key: False for key in WALLPAPER_PAGE_KEYS}


def test_qml_wallpaper_settings_detail_backdrop_and_reset(
    shell, qapp, tmp_path, monkeypatch
) -> None:
    from PySide6.QtCore import QPointF, Qt, QUrl
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from app import paths
    from app.ui.qml_bridge import WALLPAPER_PAGE_KEYS

    monkeypatch.setattr(paths, "data_root", lambda: tmp_path)

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def url_text(value: Any) -> str:
        return value.toString() if hasattr(value, "toString") else str(value)

    def click_item(item: QQuickItem) -> None:
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        window_h = shell.window.height()
        if 16 > center.y() or center.y() > window_h - 16:
            node = item.parentItem()
            while node is not None:
                if (node.property("contentY") is not None
                        and node.property("contentHeight") is not None):
                    scroll_y = float(node.property("contentY"))
                    node.setProperty(
                        "contentY",
                        max(0.0, scroll_y + center.y() - window_h / 2),
                    )
                    drain(qapp, 0.12)
                    break
                node = node.parentItem()
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(
            shell.window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.toPoint(),
        )
        drain(qapp, 0.12)

    source = tmp_path / "my wallpaper.png"
    image = QImage(400, 220, QImage.Format.Format_ARGB32)
    image.fill(QColor("#2e9bff"))
    painter = QPainter(image)
    painter.fillRect(0, 0, 200, 220, QColor("#e53935"))
    painter.end()
    assert image.save(str(source))
    original = source.read_bytes()

    toasts: list[tuple[str, str]] = []
    shell.bridge.toast.connect(lambda message, kind: toasts.append((message, kind)))

    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    content = shell.window.contentItem()
    page = find_item(content, "settingsPage")
    assert page is not None
    home = find_item(page, "settingsHome")
    assert find_item(page, "settingsRow_wallpaper_world_explorer_0") is None
    for index, target in enumerate(WALLPAPER_PAGE_KEYS):
        assert (
            find_item(home, f"settingsRow_wallpaper_{target}_{index}") is None
        ), target

    row = find_item(home, "settingsCard_wallpaper")
    assert row is not None
    click_item(row)
    assert page.property("detailKey") == "wallpaper"
    assert bool(home.property("visible")) is False
    detail = find_item(page, "settingsDetail")
    assert detail is not None and bool(detail.property("visible")) is True
    assert find_item(page, "settingsDetailIconGlyph").property("name") == "image"

    preview = find_item(page, "wallpaperOrderPreviewImage")
    pages_card = find_item(page, "wallpaperOrderPagesCard")
    choose = find_item(page, "wallpaperOrderChoose")
    assert preview is not None and pages_card is not None and choose is not None
    assert url_text(preview.property("source")) == ""
    assert bool(pages_card.property("visible")) is False

    calls: dict[str, Any] = {}

    def fake_dialog(*args: Any, **_kwargs: Any) -> tuple[str, str]:
        calls["title"] = args[1]
        calls["filter"] = args[3]
        return str(source), ""

    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        staticmethod(fake_dialog),
    )
    click_item(choose)
    assert calls["title"] == "Choose wallpaper image"
    assert calls["filter"] == "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
    assert page.property("pendingWallpaperPath") == str(source)
    assert url_text(preview.property("source")) == QUrl.fromLocalFile(str(source)).toString()
    assert bool(pages_card.property("visible")) is True
    crop_btn = find_item(page, "wallpaperOrderCrop")
    assert crop_btn is not None and bool(crop_btn.property("visible")) is True

    tile_chat = find_item(page, "wallpaperPageTile_chat")
    assert tile_chat is not None
    click_item(tile_chat)
    apply = find_item(page, "wallpaperOrderApply")
    assert apply is not None
    click_item(apply)
    assert shell.bridge.wallpaperCustom["chat"] is True
    stored_url = QUrl(shell.bridge.wallpaperSources["chat"])
    stored = Path(stored_url.toLocalFile())
    assert stored.is_file()
    assert stored.parent == tmp_path / "wallpapers"
    assert stored.read_bytes() == original
    assert source.is_file() and source.read_bytes() == original
    assert shell.repo.data["ui.wallpaper_chat"] == str(stored)
    assert ("Chat wallpaper updated", "ok") in toasts
    assert page.property("pendingWallpaperPath") == ""
    drain(qapp, 0.12)

    # Chat gets the wallpaper behind its content immediately.
    shell.bridge.navigate("chat")
    drain(qapp, 0.12)
    layer = find_item(content, "pageWallpaper")
    layer_image = find_item(content, "pageWallpaperImage")
    assert layer is not None and layer_image is not None
    assert find_item(content, "pageWallpaperOverlay") is not None
    assert wait_until(qapp, lambda: bool(layer.property("visible")), timeout=1.5)
    assert url_text(layer_image.property("source")) == stored_url.toString()

    # Other pages (and World Explorer) keep the default backdrop.
    shell.bridge.navigate("world_explorer")
    drain(qapp, 0.12)
    assert bool(layer.property("visible")) is False
    shell.bridge.navigate("voice")
    drain(qapp, 0.12)
    assert bool(layer.property("visible")) is False

    # Settings itself shows its own wallpaper on both home and detail views.
    assert shell.bridge.applyWallpaperFile("settings", str(source)) is True
    drain(qapp, 0.06)
    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    assert wait_until(qapp, lambda: bool(layer.property("visible")), timeout=1.5)
    page = find_item(content, "settingsPage")
    assert page is not None
    assert bool(find_item(page, "settingsHome").property("visible")) is True
    page.setProperty("detailKey", "wallpaper_settings")
    drain(qapp, 0.12)
    assert page.property("detailKey") == "wallpaper_settings"
    assert bool(layer.property("visible")) is True
    assert bool(find_item(page, "settingsDetail").property("visible")) is True

    # Light and dark themes both keep the wallpaper + readability overlay.
    assert shell.bridge.setThemeMode("light") is True
    drain(qapp, 0.10)
    assert bool(layer.property("visible")) is True
    assert bool(find_item(content, "pageWallpaperOverlay").property("visible")) is True
    assert shell.bridge.setThemeMode("dark") is True
    drain(qapp, 0.08)
    assert bool(layer.property("visible")) is True

    # Reset clears the stored copy and returns to the default backdrop.
    page = find_item(content, "settingsPage")
    assert page is not None
    back = find_item(page, "settingsBack")
    assert back is not None
    click_item(back)
    assert page.property("detailKey") == ""
    assert find_item(page, "settingsCard_wallpaper") is not None

    # Per-page detail remains available internally; verify its reset control.
    page.setProperty("detailKey", "wallpaper_chat")
    drain(qapp, 0.12)
    assert page.property("detailKey") == "wallpaper_chat"
    pill = find_item(page, "wallpaperStatusPill")
    reset = find_item(page, "wallpaperReset")
    assert pill is not None and reset is not None
    assert pill.property("text") == "Custom wallpaper"
    assert bool(reset.property("enabled")) is True
    click_item(reset)
    assert shell.bridge.wallpaperCustom["chat"] is False
    assert shell.bridge.wallpaperSources["chat"] == ""
    assert shell.repo.data["ui.wallpaper_chat"] == ""
    assert not stored.exists()
    assert source.is_file() and source.read_bytes() == original
    assert pill.property("text") == "Default backdrop"
    assert bool(reset.property("enabled")) is False
    assert url_text(find_item(page, "wallpaperPreviewImage").property("source")) == ""
    assert ("Chat wallpaper reset to default", "ok") in toasts
    drain(qapp, 0.08)
    shell.bridge.navigate("chat")
    drain(qapp, 0.12)
    assert bool(layer.property("visible")) is False
    assert shell.errors == []


def test_qml_wallpaper_missing_file_falls_back_to_default(
    shell, qapp, tmp_path, monkeypatch
) -> None:
    from PySide6.QtCore import QUrl
    from PySide6.QtQuick import QQuickItem

    from app import paths

    monkeypatch.setattr(paths, "data_root", lambda: tmp_path)

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    source = tmp_path / "pic.png"
    image = QImage(160, 90, QImage.Format.Format_ARGB32)
    image.fill(QColor("#11aa66"))
    assert image.save(str(source))

    assert shell.bridge.applyWallpaperFile("security", str(source)) is True
    stored = Path(QUrl(shell.bridge.wallpaperSources["security"]).toLocalFile())
    assert stored.is_file()
    stored.unlink()
    assert shell.bridge.wallpaperSources["security"] == ""
    assert shell.bridge.wallpaperCustom["security"] is False

    # A stale path loaded from settings also falls back to the default.
    shell.repo.data["ui.wallpaper_security"] = str(stored)
    shell.bridge.reloadSettings()
    drain(qapp, 0.08)
    assert shell.bridge.wallpaperSources["security"] == ""
    assert shell.bridge.wallpaperCustom["security"] is False
    assert shell.bridge.wallpaperCustomFor("security") is False
    shell.bridge.navigate("security")
    drain(qapp, 0.12)
    layer = find_item(shell.window.contentItem(), "pageWallpaper")
    assert layer is not None and bool(layer.property("visible")) is False

    # Reset clears the stale setting and never removes the user's original.
    assert shell.bridge.resetWallpaper("security") is True
    assert shell.repo.data["ui.wallpaper_security"] == ""
    assert source.is_file()
    assert shell.errors == []


def test_qml_light_theme_pages_render(shell, qapp) -> None:
    assert shell.bridge.setThemeMode("light") is True
    drain(qapp, 0.05)
    assert shell.bridge.theme.dark is False
    for page in PAGE_KEYS:
        shell.bridge.navigate(page)
        drain(qapp, 0.08)
        assert shell.bridge.page == page
    drain(qapp, 0.08)
    assert shell.errors == []
    assert shell.bridge.setThemeMode("dark") is True
    drain(qapp, 0.05)
    assert shell.bridge.theme.dark is True


def test_qml_security_and_lock_overlay_states(shell, qapp) -> None:
    shell.security.pin = True
    shell.security.face = True
    shell.security.voiceprint = True
    shell.security.alert_items = [
        {"timestamp": "10:00", "detail": "Wrong PIN entered"},
        {"timestamp": "10:05", "detail": "Locked manually"},
    ]
    shell.bridge.navigate("security")
    drain(qapp, 0.08)
    assert shell.bridge.pinSet is True
    assert shell.bridge.faceAvailable is True
    assert shell.bridge.voiceprintEnrolled is True
    assert len(shell.bridge.securityAlerts) == 2
    assert shell.bridge.lockNow() is True
    drain(qapp, 0.08)
    assert shell.bridge.sessionLocked is True
    assert shell.bridge.unlockSession("0000") is False
    drain(qapp, 0.05)
    assert shell.bridge.sessionLocked is True
    assert shell.bridge.unlockSession("1234") is True
    drain(qapp, 0.08)
    assert shell.bridge.sessionLocked is False
    assert shell.errors == []


def test_qml_phone_remote_states(shell, qapp) -> None:
    shell.tokens.items = [
        {
            "device_id": "a" * 32,
            "name": "Test Phone",
            "app_version": "1.2.3",
            "last_ip": "192.168.1.42",
            "last_seen": 1760100000,
        }
    ]
    shell.bridge.navigate("phone_remote")
    assert wait_until(qapp, lambda: len(shell.bridge.devices) == 1)
    drain(qapp, 0.08)

    shell.bridge._server_running = True
    shell.bridge._server_address = "http://192.168.1.5:8420"
    shell.bridge._server_status_text = "Running · http://192.168.1.5:8420"
    shell.bridge._pairing_pin = "123456"
    shell.bridge._pairing_pin_seconds = 60
    shell.bridge._remote_status_text = "Session active — phone screen streaming"
    shell.bridge._remote_session_active = True
    shell.bridge._remote_has_frame = False
    shell.bridge.serverChanged.emit()
    shell.bridge.pairingChanged.emit()
    shell.bridge.remoteChanged.emit()
    drain(qapp, 0.12)
    assert shell.bridge.serverRunning is True
    assert shell.bridge.pairingPin == "123456"
    assert shell.bridge.remoteSessionActive is True
    assert shell.errors == []

    shell.bridge._remote_session_active = False
    shell.bridge.remoteChanged.emit()
    drain(qapp, 0.05)
    assert shell.errors == []


def test_qml_phone_remote_pairing_gate_and_classic_features(
    shell, qapp, tmp_path
) -> None:
    from pathlib import Path

    text = (qml_dir() / "pages" / "PhoneRemotePage.qml").read_text(encoding="utf-8")
    assert 'objectName: "phoneRemotePage"' in text
    assert 'objectName: "phonePairingPin"' in text
    assert 'objectName: "phonePairingQr"' in text
    assert "bridge.ensurePairingReady()" in text
    assert "readonly property bool remoteMode: bridge.serverRunning" in text
    assert "Check again" in text and "bridge.retryRemoteSessionNow()" in text
    assert "bridge.cancelRemoteRetry()" in text
    assert "bridge.allowRemoteApproval()" in text and "bridge.denyRemoteApproval()" in text
    assert "Phone Screen" in text and "Phone Files" in text
    assert "↑ Up" in text and "↻ Refresh" in text and "↑ Upload" in text
    assert "Type Text..." in text and "typeDialogOpen" in text
    assert "bridge.chooseRemoteDownload(" in text

    def find_item(root, name):
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    bridge = shell.bridge
    bridge.navigate("phone_remote")
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "phoneRemotePage")
    assert page is not None
    # No server / no paired phone -> pairing gate (QR + PIN), not remote view.
    assert page.property("remoteMode") is False

    shell.tokens.items = [
        {
            "device_id": "a" * 32,
            "name": "Test Phone",
            "app_version": "1.2.3",
            "last_ip": "192.168.1.42",
            "last_seen": 1760100000,
        }
    ]
    bridge._server_running = True
    bridge._server_address = "http://192.168.1.5:8420"
    bridge._server_status_text = "Running · http://192.168.1.5:8420"
    bridge.serverChanged.emit()
    bridge.refreshDevices()
    assert wait_until(
        qapp,
        lambda: len(bridge.devices) == 1 and page.property("remoteMode") is True,
    )

    class FakeRemoteClient:
        is_active = True

        def __init__(self) -> None:
            self.uploaded: list[tuple[str, str]] = []
            self.downloaded: list[tuple[str, str]] = []
            self.inputs: list[list[dict[str, Any]]] = []
            self.paths: list[str] = []
            self.status = {"screen_share": True}

        def list_files(self, path: str) -> dict[str, Any]:
            self.paths.append(path)
            return {
                "entries": [
                    {"name": "Docs", "is_dir": True, "size": None, "path": path + "/Docs"},
                    {"name": "a.txt", "is_dir": False, "size": 12, "path": path + "/a.txt"},
                ]
            }

        def upload_file(self, local_path: str, remote_path: str) -> dict[str, Any]:
            self.uploaded.append((local_path, remote_path))
            return {"size": 7}

        def download_file(self, path: str, dest_path: str) -> None:
            self.downloaded.append((path, dest_path))
            Path(dest_path).write_bytes(b"hello")

        def get_remote_status(self, host: str) -> dict[str, Any]:
            return dict(self.status)

        def start_session(self, host: str) -> dict[str, Any]:
            return {"status": "started"}

        def stop_session(self) -> None:
            return None

        def get_request_status(self, host: str, token: str) -> dict[str, Any]:
            return {"status": "pending"}

        def send_ws_input(self, events: list[dict[str, Any]]) -> None:
            self.inputs.append(events)

    client = FakeRemoteClient()
    bridge._remote_client = client
    bridge._remote_host = "192.168.1.42"
    bridge._remote_session_active = True
    bridge._remote_status_text = "Session active — phone screen streaming"
    bridge.remoteChanged.emit()
    bridge._begin_remote_files()
    assert wait_until(qapp, lambda: len(bridge.remoteFiles) == 2)
    assert bridge.remoteCurrentPath == "/storage/emulated/0/Download"
    assert bridge.remoteCanGoUp is False
    drain(qapp, 0.08)
    assert shell.errors == []

    bridge.openRemotePath("/storage/emulated/0/Download/Docs")
    assert wait_until(
        qapp,
        lambda: bridge.remoteCurrentPath == "/storage/emulated/0/Download/Docs"
        and not bridge.remoteFilesBusy,
    )
    assert bridge.remoteCanGoUp is True
    bridge.remoteFileGoUp()
    assert wait_until(
        qapp,
        lambda: bridge.remoteCurrentPath == "/storage/emulated/0/Download"
        and not bridge.remoteFilesBusy,
    )

    toasts: list[tuple[str, str]] = []
    bridge.toast.connect(lambda message, kind: toasts.append((message, kind)))
    local = tmp_path / "up.txt"
    local.write_text("hi", encoding="utf-8")
    assert bridge.uploadRemoteFile(str(local)) is True
    assert wait_until(qapp, lambda: len(client.uploaded) == 1)
    assert wait_until(qapp, lambda: not bridge.remoteUploadBusy)
    assert any("Uploaded" in message for message, _kind in toasts)
    dest = tmp_path / "down.txt"
    assert bridge.downloadRemoteFile("/storage/emulated/0/Download/a.txt", str(dest)) is True
    assert wait_until(qapp, lambda: len(client.downloaded) == 1 and dest.is_file())
    assert dest.read_bytes() == b"hello"

    bridge._remote_approval_pending = True
    bridge._remote_approval_seconds = 30
    bridge.remoteChanged.emit()
    drain(qapp, 0.06)
    bridge.allowRemoteApproval()
    assert toasts[-1] == ("Phone-la Allow tap pannunga", "warn")
    bridge.denyRemoteApproval()
    assert bridge.remoteApprovalPending is False
    assert not bridge._remote_approval_timer.isActive()

    bridge._on_remote_start({"status": "needs_screen_share", "description": "Screen share is off"})
    assert bridge.remoteNeedScreenShare is True
    assert "Screen share is off" in bridge.remoteHintText
    assert bridge._remote_retry_timer.isActive()
    drain(qapp, 0.1)
    assert shell.errors == []
    bridge.cancelRemoteRetry()
    assert bridge.remoteNeedScreenShare is False
    assert bridge.remoteHintText == ""
    assert not bridge._remote_retry_timer.isActive()
    drain(qapp, 0.08)
    assert shell.errors == []


def test_qml_settings_phone_server_pairing_ui(shell, qapp) -> None:
    def find_item(root, name):
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    bridge = shell.bridge
    bridge.navigate("settings")
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "settingsPage")
    assert page is not None
    page.setProperty("detailKey", "server")
    drain(qapp, 0.08)

    status = find_item(page, "settingsPairingStatus")
    start = find_item(page, "settingsPairingStart")
    stop = find_item(page, "settingsPairingStop")
    pin = find_item(page, "settingsPairingPin")
    qr = find_item(page, "settingsPairingQr")
    assert all(item is not None for item in (status, start, stop, pin, qr))
    assert status.property("text") == "Stopped"
    assert start.property("visible") is True
    assert stop.property("visible") is False
    assert pin.isVisible() is False
    assert qr.isVisible() is False

    bridge._server_running = True
    bridge._server_address = "http://192.168.1.5:8420"
    bridge._server_status_text = "Running · http://192.168.1.5:8420"
    bridge._pairing_pin = "654321"
    bridge._pairing_pin_seconds = 45
    bridge._pairing_qr_active = True
    bridge._pairing_qr_source = ""
    bridge._pairing_qr_seconds = 30
    bridge.serverChanged.emit()
    bridge.pairingChanged.emit()
    drain(qapp, 0.12)

    assert status.property("text") == "Online"
    assert start.property("visible") is False
    assert stop.property("visible") is True
    assert pin.isVisible() is True
    assert pin.property("text") == "654321"
    assert qr.isVisible() is True
    assert shell.errors == []


def test_bridge_ensure_pairing_ready_generates_pin_and_qr(shell, monkeypatch) -> None:
    bridge = shell.bridge
    calls: list[str] = []
    monkeypatch.setattr(bridge, "_pairing_manager", lambda: object())
    monkeypatch.setattr(bridge, "generatePairingPin", lambda: calls.append("pin"))
    monkeypatch.setattr(bridge, "generatePairingQr", lambda: calls.append("qr"))
    bridge._pairing_pin = ""
    bridge._pairing_qr_active = False
    bridge.ensurePairingReady()
    assert calls == ["pin", "qr"]
    calls.clear()
    bridge._pairing_pin = "123456"
    bridge._pairing_qr_active = True
    bridge.ensurePairingReady()
    assert calls == []
    bridge._pairing_pin = ""
    bridge._pairing_qr_active = False
    monkeypatch.setattr(bridge, "_pairing_manager", lambda: None)
    bridge.ensurePairingReady()
    assert calls == []


def test_bridge_save_settings_updates_theme_and_cloud(shell, qapp) -> None:
    bridge = shell.bridge
    repo = shell.repo
    chat = shell.chat

    chat_events: list[int] = []
    settings_events: list[int] = []
    bridge.chatChanged.connect(lambda: chat_events.append(1))
    bridge.settingsChanged.connect(lambda: settings_events.append(1))

    assert bridge.saveSettings({"ui.theme": "light", "engine.temperature": 0.9}) is True
    assert repo.data["ui.theme"] == "light"
    assert repo.data["engine.temperature"] == 0.9
    assert bridge.themeMode == "light"
    assert bridge.theme.mode == "light"
    assert bridge.theme.dark is False
    assert settings_events
    assert chat_events  # engine.* triggers chatChanged

    # Changing engine connection details refreshes engine health in the background.
    before = shell.engine.health_calls
    assert bridge.saveSettings({"engine.model": "maya-4b-GGUF"}) is True
    assert wait_until(qapp, lambda: shell.engine.health_calls > before)

    # Cloud toggle updates the chat page flags; an active cloud route turns off
    # when cloud becomes unavailable.
    chat.cloud_configured = True
    bridge.setChatCloud(True)
    assert bridge.chatCloud is True
    assert bridge.cloudAvailable is True
    chat_events.clear()
    assert bridge.saveSettings({"cloud.enabled": False}) is True
    assert repo.data["cloud.enabled"] is False
    assert bridge.cloudEnabled is False
    assert bridge.cloudAvailable is False
    assert bridge.chatCloud is False
    assert chat_events


def test_bridge_save_cloud_key(shell, qapp) -> None:
    bridge = shell.bridge
    cloud = shell.cloud
    chat = shell.chat
    toasts: list[tuple[str, str]] = []
    bridge.toast.connect(lambda message, kind: toasts.append((message, kind)))

    assert bridge.saveCloudKey("   ") is False
    assert toasts[-1][1] == "warn"
    assert cloud.saved == []

    cloud.result = {"ok": True}
    assert bridge.saveCloudKey("AIza-test-key") is True
    assert cloud.saved == ["AIza-test-key"]
    assert toasts[-1] == ("Gemini key saved to .env (value never shown)", "ok")

    cloud.result = {"ok": False, "error": "invalid key"}
    assert bridge.saveCloudKey("bad-key") is False
    assert toasts[-1] == ("invalid key", "error")

    chat.cloud_configured = True
    chat_events: list[int] = []
    bridge.chatChanged.connect(lambda: chat_events.append(1))
    cloud.result = {"ok": True}
    assert bridge.saveCloudKey("AIza-test-key") is True
    assert chat_events


def test_qml_js_calls_bridge_slots_and_signals(shell, qapp) -> None:
    """QML JS objects convert to dicts for `saveSettings(QVariantMap)`."""
    from PySide6.QtQml import QQmlEngine, QQmlExpression

    engine = QQmlEngine()
    engine.rootContext().setContextProperty("bridge", shell.bridge)
    try:
        expr = QQmlExpression(
            engine.rootContext(),
            None,
            "bridge.saveSettings({'engine.temperature': 0.42, 'ui.theme': 'light'})",
        )
        result, _ = expr.evaluate()
        assert not expr.hasError(), expr.error().toString()
        assert result is True
        assert shell.repo.data["engine.temperature"] == 0.42
        assert shell.repo.data["ui.theme"] == "light"
        assert shell.bridge.themeMode == "light"

        toasts: list[tuple[str, str]] = []
        shell.bridge.toast.connect(lambda message, kind: toasts.append((message, kind)))
        expr2 = QQmlExpression(
            engine.rootContext(),
            None,
            "(bridge.navigate('settings'), bridge.toast('Saved from QML', 'ok'), undefined)",
        )
        expr2.evaluate()
        assert not expr2.hasError(), expr2.error().toString()
        assert shell.bridge.page == "settings"
        assert toasts == [("Saved from QML", "ok")]

        expr3 = QQmlExpression(engine.rootContext(), None, "bridge.saveCloudKey('')")
        saved, _ = expr3.evaluate()
        assert saved is False
        assert not expr3.hasError(), expr3.error().toString()
        assert toasts[-1][1] == "warn"
    finally:
        engine.deleteLater()
        qapp.processEvents()


def test_create_qml_app_rejects_missing_source(shell, qapp, tmp_path) -> None:
    missing = tmp_path / "missing.qml"
    with pytest.raises(FileNotFoundError):
        create_qml_app(bridge=shell.bridge, qml_path=missing)


def test_create_qml_app_ignores_widgets_theme_manager(qapp) -> None:
    """`run_gui` passes `ThemeManager`; QML must still get a `QmlTheme`."""
    repo = MemoryRepository()
    repo.data["ui.theme"] = "light"
    external_theme = SimpleNamespace(mode="light")

    controller = create_qml_app(repository=repo, theme=external_theme)
    window = controller.window()
    try:
        bridge = controller.bridge
        assert isinstance(bridge.theme, QmlTheme)
        assert bridge.theme.mode == "light"
        assert bridge.themeMode == "light"
        assert window is not None
        assert window.property("title") == "Maya AI"
    finally:
        controller.shutdown()
        if window is not None:
            window.hide()


def test_qml_dir_env_override(monkeypatch, tmp_path) -> None:
    override = tmp_path / "qml-copy"
    override.mkdir()
    (override / "main.qml").write_text("import QtQuick\nItem {}\n", encoding="utf-8")
    monkeypatch.setenv("MAYA_QML_DIR", str(override))
    assert qml_dir() == override
    monkeypatch.delenv("MAYA_QML_DIR", raising=False)
    assert (qml_dir() / "main.qml").is_file()


def test_qml_settings_security_row_opens_security_page(shell, qapp) -> None:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "settingsPage")
    assert page is not None
    home = find_item(page, "settingsHome")
    row = find_item(home, "settingsCard_security")
    assert row is not None
    center = row.mapToScene(QPointF(row.width() / 2, row.height() / 2))
    QTest.mouseClick(
        shell.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        center.toPoint(),
    )
    drain(qapp, 0.15)
    assert shell.bridge.page == "security"
    assert shell.errors == []


def test_qml_wallpaper_choose_image_then_multi_select_pages(
    shell, qapp, tmp_path, monkeypatch
) -> None:
    from PySide6.QtCore import QPointF, Qt, QUrl
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from app import paths

    monkeypatch.setattr(paths, "data_root", lambda: tmp_path)

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def click_item(item: QQuickItem) -> None:
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        window_h = shell.window.height()
        if 16 > center.y() or center.y() > window_h - 16:
            node = item.parentItem()
            while node is not None:
                if (node.property("contentY") is not None
                        and node.property("contentHeight") is not None):
                    scroll_y = float(node.property("contentY"))
                    node.setProperty(
                        "contentY",
                        max(0.0, scroll_y + center.y() - window_h / 2),
                    )
                    drain(qapp, 0.12)
                    break
                node = node.parentItem()
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(
            shell.window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.toPoint(),
        )
        drain(qapp, 0.12)

    def url_text(value: Any) -> str:
        return value.toString() if hasattr(value, "toString") else str(value)

    source = tmp_path / "shared-wallpaper.png"
    image = QImage(320, 180, QImage.Format.Format_ARGB32)
    image.fill(QColor("#2e9bff"))
    painter = QPainter(image)
    painter.fillRect(0, 0, 160, 180, QColor("#e53935"))
    painter.end()
    assert image.save(str(source))
    original = source.read_bytes()

    toasts: list[tuple[str, str]] = []
    shell.bridge.toast.connect(lambda message, kind: toasts.append((message, kind)))

    calls: dict[str, Any] = {}

    def fake_dialog(*args: Any, **_kwargs: Any) -> tuple[str, str]:
        calls["title"] = args[1]
        calls["filter"] = args[3]
        return str(source), ""

    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        staticmethod(fake_dialog),
    )

    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "settingsPage")
    assert page is not None
    home = find_item(page, "settingsHome")
    wallpaper_row = find_item(home, "settingsCard_wallpaper")
    assert wallpaper_row is not None
    click_item(wallpaper_row)
    assert page.property("detailKey") == "wallpaper"
    assert find_item(page, "settingsDetailIconGlyph").property("name") == "image"

    pages_card = find_item(page, "wallpaperOrderPagesCard")
    assert pages_card is not None
    assert bool(pages_card.property("visible")) is False
    preview = find_item(page, "wallpaperOrderPreviewImage")
    assert preview is not None
    assert url_text(preview.property("source")) == ""

    choose = find_item(page, "wallpaperOrderChoose")
    assert choose is not None
    click_item(choose)
    assert calls["title"] == "Choose wallpaper image"
    assert calls["filter"] == "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
    assert page.property("pendingWallpaperPath") == str(source)
    assert bool(pages_card.property("visible")) is True
    expected_url = QUrl.fromLocalFile(str(source)).toString()
    assert url_text(preview.property("source")) == expected_url

    tile_chat = find_item(page, "wallpaperPageTile_chat")
    tile_security = find_item(page, "wallpaperPageTile_security")
    tile_voice = find_item(page, "wallpaperPageTile_voice")
    assert tile_chat is not None and tile_security is not None and tile_voice is not None
    assert bool(tile_chat.property("selected")) is False
    assert bool(tile_security.property("selected")) is False

    click_item(tile_chat)
    click_item(tile_security)
    assert bool(tile_chat.property("selected")) is True
    assert bool(tile_security.property("selected")) is True
    assert bool(tile_voice.property("selected")) is False

    apply = find_item(page, "wallpaperOrderApply")
    assert apply is not None
    assert bool(apply.property("enabled")) is True
    click_item(apply)

    assert shell.bridge.wallpaperCustom["chat"] is True
    assert shell.bridge.wallpaperCustom["security"] is True
    assert shell.bridge.wallpaperCustom["voice"] is False
    chat_stored = Path(QUrl(shell.bridge.wallpaperSources["chat"]).toLocalFile())
    security_stored = Path(
        QUrl(shell.bridge.wallpaperSources["security"]).toLocalFile()
    )
    assert chat_stored.is_file() and chat_stored.read_bytes() == original
    assert security_stored.is_file() and security_stored.read_bytes() == original
    assert chat_stored != security_stored
    assert str(chat_stored) == shell.repo.data["ui.wallpaper_chat"]
    assert str(security_stored) == shell.repo.data["ui.wallpaper_security"]
    assert not shell.repo.data.get("ui.wallpaper_voice")
    assert source.is_file() and source.read_bytes() == original
    assert page.property("pendingWallpaperPath") == ""
    assert bool(pages_card.property("visible")) is False
    assert ("Wallpaper applied to 2 pages", "ok") in toasts
    assert shell.errors == []


def test_qml_wallpaper_full_preview_optional_crop(
    shell, qapp, tmp_path, monkeypatch
) -> None:
    from PySide6.QtCore import QPointF, Qt, QUrl
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from app import paths

    monkeypatch.setattr(paths, "data_root", lambda: tmp_path)

    def find_item(root: QQuickItem, name: str) -> QQuickItem | None:
        if root.objectName() == name:
            return root
        for child in root.childItems():
            found = find_item(child, name)
            if found is not None:
                return found
        return None

    def click_item(item: QQuickItem) -> None:
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        window_h = shell.window.height()
        if 16 > center.y() or center.y() > window_h - 16:
            node = item.parentItem()
            while node is not None:
                if (node.property("contentY") is not None
                        and node.property("contentHeight") is not None):
                    scroll_y = float(node.property("contentY"))
                    node.setProperty(
                        "contentY",
                        max(0.0, scroll_y + center.y() - window_h / 2),
                    )
                    drain(qapp, 0.12)
                    break
                node = node.parentItem()
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(
            shell.window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.toPoint(),
        )
        drain(qapp, 0.12)

    def url_text(value: Any) -> str:
        return value.toString() if hasattr(value, "toString") else str(value)

    source = tmp_path / "landscape.png"
    image = QImage(600, 400, QImage.Format.Format_ARGB32)
    image.fill(QColor("#2e9bff"))
    painter = QPainter(image)
    painter.fillRect(0, 0, 300, 400, QColor("#e53935"))
    painter.end()
    assert image.save(str(source))
    original = source.read_bytes()

    toasts: list[tuple[str, str]] = []
    shell.bridge.toast.connect(lambda message, kind: toasts.append((message, kind)))
    saved_crops: list[str] = []
    shell.bridge.wallpaperCropSaved.connect(saved_crops.append)

    def fake_dialog(*args: Any, **_kwargs: Any) -> tuple[str, str]:
        return str(source), ""

    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName",
        staticmethod(fake_dialog),
    )

    shell.bridge.navigate("settings")
    drain(qapp, 0.12)
    page = find_item(shell.window.contentItem(), "settingsPage")
    assert page is not None
    home = find_item(page, "settingsHome")
    wallpaper_row = find_item(home, "settingsCard_wallpaper")
    assert wallpaper_row is not None
    click_item(wallpaper_row)
    assert page.property("detailKey") == "wallpaper"

    click_item(find_item(page, "wallpaperOrderChoose"))
    preview = find_item(page, "wallpaperOrderPreviewImage")
    assert preview is not None
    assert url_text(preview.property("source")) == QUrl.fromLocalFile(str(source)).toString()
    # Full image is shown with PreserveAspectFit (no crop on selection);
    # the static source test verifies the fill mode.
    assert page.property("pendingWallpaperCropped") is False

    crop_btn = find_item(page, "wallpaperOrderCrop")
    assert crop_btn is not None
    assert bool(crop_btn.property("visible")) is True
    assert crop_btn.property("text") == "Edit / Crop"

    # Open the crop dialog, then cancel: original preview stays untouched.
    click_item(crop_btn)
    assert shell.bridge.wallpaperCropActive is True
    content = shell.window.contentItem()
    dialog = find_item(content, "wallpaperCropDialog")
    assert dialog is not None and bool(dialog.property("visible")) is True
    assert find_item(dialog, "wallpaperCropTitle").property("text") == "Crop wallpaper"
    crop_image = find_item(dialog, "wallpaperCropImage")
    assert crop_image is not None
    assert url_text(crop_image.property("source")) == shell.bridge.wallpaperCropSource
    crop_preview_path = Path(QUrl(shell.bridge.wallpaperCropSource).toLocalFile())
    assert crop_preview_path.is_file()
    click_item(find_item(dialog, "wallpaperCropCancel"))
    assert shell.bridge.wallpaperCropActive is False
    assert not crop_preview_path.exists()
    assert page.property("pendingWallpaperPath") == str(source)
    assert page.property("pendingWallpaperCropped") is False
    assert url_text(preview.property("source")) == QUrl.fromLocalFile(str(source)).toString()
    assert crop_btn.property("text") == "Edit / Crop"

    # Crop again and save: 16:9 cropped PNG becomes the draft image.
    click_item(crop_btn)
    assert shell.bridge.wallpaperCropActive is True
    click_item(find_item(dialog, "wallpaperCropSave"))
    assert shell.bridge.wallpaperCropActive is False
    assert len(saved_crops) == 1
    cropped_path = Path(saved_crops[0])
    assert cropped_path.is_file()
    cropped_image = QImage(str(cropped_path))
    assert not cropped_image.isNull()
    assert (cropped_image.width(), cropped_image.height()) == (1920, 1080)
    assert page.property("pendingWallpaperPath") == str(cropped_path)
    assert page.property("pendingWallpaperCropped") is True
    assert url_text(preview.property("source")) == QUrl.fromLocalFile(str(cropped_path)).toString()
    assert crop_btn.property("text") == "Edit crop"
    assert source.read_bytes() == original

    # Reopening crop and cancelling keeps the earlier saved crop.
    click_item(crop_btn)
    assert shell.bridge.wallpaperCropActive is True
    click_item(find_item(dialog, "wallpaperCropCancel"))
    assert shell.bridge.wallpaperCropActive is False
    assert page.property("pendingWallpaperPath") == str(cropped_path)
    assert page.property("pendingWallpaperCropped") is True
    assert cropped_path.is_file()

    # Apply the cropped image to two pages only.
    cropped_bytes = cropped_path.read_bytes()
    click_item(find_item(page, "wallpaperPageTile_chat"))
    click_item(find_item(page, "wallpaperPageTile_voice"))
    click_item(find_item(page, "wallpaperOrderApply"))
    assert shell.bridge.wallpaperCustom["chat"] is True
    assert shell.bridge.wallpaperCustom["voice"] is True
    assert shell.bridge.wallpaperCustom["security"] is False
    chat_stored = Path(QUrl(shell.bridge.wallpaperSources["chat"]).toLocalFile())
    voice_stored = Path(QUrl(shell.bridge.wallpaperSources["voice"]).toLocalFile())
    assert chat_stored != voice_stored
    assert chat_stored.read_bytes() == cropped_bytes
    assert voice_stored.read_bytes() == cropped_bytes
    assert page.property("pendingWallpaperPath") == ""
    assert not cropped_path.exists()
    assert ("Wallpaper applied to 2 pages", "ok") in toasts
    assert shell.errors == []

    # Bridge validation for bad crop input.
    assert shell.bridge.prepareWallpaperCrop(str(tmp_path / "missing.png")) is False
    assert shell.bridge.applyWallpaperCrop(0.5, 0.5, 1.0) is False
    assert shell.errors == []
