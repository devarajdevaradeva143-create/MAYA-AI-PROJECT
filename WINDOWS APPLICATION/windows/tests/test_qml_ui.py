"""QML shell smoke tests (offscreen, fully fake services)."""

from __future__ import annotations

import os
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QColor, QImage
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
    assert "Always with you" in main_text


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
