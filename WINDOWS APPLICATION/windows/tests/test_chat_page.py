"""Chat page tests: streaming UI, stop, retry, persona, health banner."""

from __future__ import annotations

import getpass
import re
import threading
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QWidget

from app.services.chat_service import ChatService
from app.settings_repository import SettingsRepository
from app.ui.pages.chat_page import ChatPage
from app.ui.widgets.glass import BackgroundWidget
from app.ui.widgets.message_bubble import MessageBubble
from tests.fakes import FakeEngine


class GatedEngine(FakeEngine):
    """First chunk immediately, second only after the test opens the gate."""

    def __init__(self) -> None:
        super().__init__(chunks=[])
        self.gate = threading.Event()

    def chat_stream(self, messages):
        del messages
        yield "first"
        self.gate.wait(5)
        yield " second"


class FlakyEngine(FakeEngine):
    """Fails the first stream, then works (retry test)."""

    def __init__(self) -> None:
        super().__init__(chunks=[])
        self.calls = 0

    def chat_stream(self, messages):
        del messages
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("connection refused")
        yield "recovered"


def _page(qtbot, tmp_path: Path, engine=None, **kwargs) -> ChatPage:
    chat = ChatService(
        engine or FakeEngine(chunks=["Van", "akkam"]),
        tmp_path / "chat_history.json",
        persona_loader=lambda name: f"PROMPT:{name}",
        **kwargs,
    )
    page = ChatPage(chat, chat.engine)
    qtbot.addWidget(page)
    page.show()
    return page


def test_send_streams_reply_into_bubbles(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.composer.setPlainText("hi")
    page.send_button.click()

    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)
    assert page.bubbles() == [("user", "hi"), ("assistant", "Vanakkam")]
    assert page.composer.toPlainText() == ""


def test_reply_says_who_answered(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.composer.setPlainText("hi")
    page.send_button.click()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    labels = [row.findChild(MessageBubble).source for row in page._rows]
    assert labels == ["", "Lemonade (local)"]
    # Model label now shows the actual model name from health response
    assert "qwen3.5-2b-FLM" in page._model_label.text()


def test_cloud_reply_says_gemini_answered(qtbot, tmp_path) -> None:
    page = _page(
        qtbot,
        tmp_path,
        cloud=FakeCloud(),
        settings=FakeSettings(**{"engine.enabled": False}),
    )

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    labels = [row.findChild(MessageBubble).source for row in page._rows]
    assert labels == ["", "Gemini (cloud)"]
    assert "Gemini" in page._model_label.text()


def test_empty_input_does_nothing(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.send()

    assert page.bubbles() == []
    assert not page.is_generating


def test_stop_cancels_and_shows_info_banner(qtbot, tmp_path) -> None:
    engine = GatedEngine()
    page = _page(qtbot, tmp_path, engine)

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: page.is_generating, timeout=2000)
    qtbot.waitUntil(lambda: "first" in page.bubbles()[-1][1], timeout=3000)

    page.stop()
    engine.gate.set()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert "Stopped" in page.banner_text
    # The partial text stays visible; it is simply not persisted.
    assert page.bubbles() == [("user", "hi"), ("assistant", "first")]
    assert page.chat.messages() == []


def test_error_banner_and_retry(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path, FlakyEngine())

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert "could not reach" in page.banner_text.lower() or "chat failed" in page.banner_text.lower()
    assert page.bubbles() == [("user", "hi")]

    page.retry()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert page.bubbles() == [("user", "hi"), ("assistant", "recovered")]
    assert page.banner_text == ""


def test_persona_switch_without_ask_clears_transcript(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)
    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert page.switch_persona("teacher", ask=False) is True

    assert page.bubbles() == []
    assert page.persona_combo.currentData() == "teacher"
    assert page.chat.persona == "teacher"


def test_new_chat_clears_transcript(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)
    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert page.new_chat(ask=False) is True

    assert page.bubbles() == []
    assert page.chat.messages() == []


def test_enter_sends_and_shift_enter_does_not(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.composer.setPlainText("hi")
    qtbot.keyClick(page.composer, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    assert page.bubbles() == []

    qtbot.keyClick(page.composer, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert page.bubbles()[0] == ("user", "hi")


def test_health_failure_shows_banner(qtbot, tmp_path) -> None:
    engine = FakeEngine()
    engine.health = lambda: {"ok": False, "error": "Lemonade is not running"}
    page = _page(qtbot, tmp_path, engine)

    qtbot.waitUntil(lambda: "offline" in page.banner_text.lower(), timeout=5000)
    assert "Lemonade is not running" in page.banner_text


def test_health_success_sets_model_label(qtbot, tmp_path) -> None:
    engine = FakeEngine()
    engine.health = lambda: {"ok": True, "models": ["qwen3.5-2b-FLM"]}
    page = _page(qtbot, tmp_path, engine)

    qtbot.waitUntil(lambda: page._model_label.text() == "qwen3.5-2b-FLM", timeout=5000)
    assert page.banner_text == ""


class FakeCloud:
    """Cloud stand-in for the Gemini fallback (no network)."""

    def __init__(self, reply: str = "cloud answer") -> None:
        self.reply = reply
        self.available = True
        self.model = "gemini-3.5-flash-lite"
        self.sent: list[str] = []

    def chat_stream(self, text: str):
        self.sent.append(text)
        yield self.reply


def test_engine_failure_sends_to_gemini_directly(qtbot, tmp_path) -> None:
    cloud = FakeCloud()
    page = _page(qtbot, tmp_path, FlakyEngine(), cloud=cloud)

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    # Local engine failed: Gemini answers at once, no per-message click.
    assert cloud.sent == ["hi"]  # only the typed message leaves the laptop
    assert page.bubbles() == [("user", "hi"), ("assistant", "cloud answer")]
    assert "lemonade failed" in page.banner_text.lower()
    assert "Only your message was sent" in page.banner_text
    assert page.chat.messages()[-1] == {"role": "assistant", "content": "cloud answer"}


def test_empty_reply_does_not_leave_thinking_placeholder(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path, FakeEngine(chunks=[]))

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert page.bubbles() == [("user", "hi")]
    assert "empty reply" in page.banner_text.lower()


def test_local_failure_keeps_only_the_gemini_reply(qtbot, tmp_path) -> None:
    class HalfEngine(FakeEngine):
        def chat_stream(self, messages):
            del messages
            yield "half"
            raise RuntimeError("connection lost")

    page = _page(qtbot, tmp_path, HalfEngine(chunks=[]), cloud=FakeCloud())

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert page.bubbles() == [("user", "hi"), ("assistant", "cloud answer")]
    labels = [row.findChild(MessageBubble).source for row in page._rows]
    assert labels == ["", "Gemini (cloud)"]


def test_engine_failure_without_cloud_shows_engine_error(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path, FlakyEngine())

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert "gemini" not in page.banner_text.lower()
    assert "engine" in page.banner_text.lower()


class FakeSettings:
    """Settings stand-in exposing `.get` (engine switch tests)."""

    def __init__(self, **values) -> None:
        self.values = values

    def get(self, key: str, default=None):
        return self.values.get(key, default)


def test_local_engine_off_sends_to_gemini_directly(qtbot, tmp_path) -> None:
    cloud = FakeCloud()
    page = _page(
        qtbot,
        tmp_path,
        cloud=cloud,
        settings=FakeSettings(**{"engine.enabled": False}),
    )

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    # No per-message permission: Gemini is called straight away.
    assert cloud.sent == ["hi"]
    assert page.bubbles() == [("user", "hi"), ("assistant", "cloud answer")]
    assert "lemonade is off" in page.banner_text.lower()
    assert "only your message was sent" in page.banner_text.lower()


def test_local_engine_off_without_cloud_points_to_settings(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path, settings=FakeSettings(**{"engine.enabled": False}))

    page.composer.setPlainText("hi")
    page.send()

    assert not page.is_generating
    assert "settings" in page.banner_text.lower()


def test_engine_off_names_switched_off_gemini(qtbot, tmp_path) -> None:
    cloud = FakeCloud()
    cloud.available = False
    cloud.enabled = False
    cloud.configured = True
    page = _page(
        qtbot,
        tmp_path,
        cloud=cloud,
        settings=FakeSettings(**{"engine.enabled": False}),
    )

    page.composer.setPlainText("hi")
    page.send()

    assert "switched off" in page.banner_text.lower()
    assert "key" not in page.banner_text.lower()


def test_stale_health_probe_is_ignored_after_switch_off(qtbot, tmp_path) -> None:
    settings = FakeSettings(**{"engine.enabled": True})
    page = _page(qtbot, tmp_path, settings=settings)

    settings.values["engine.enabled"] = False
    page._on_health(True, "", "qwen3.5-2b-FLM")

    assert "qwen" not in page._model_label.text()
    assert page._model_label.text() == "Lemonade off"


def test_history_loads_on_open(qtbot, tmp_path) -> None:
    first = ChatService(
        FakeEngine(reply="stored reply"),
        tmp_path / "chat_history.json",
        persona_loader=lambda name: "P",
    )
    first.send("remember me")

    page = _page(qtbot, tmp_path)

    assert page.bubbles() == [
        ("user", "remember me"),
        ("assistant", "stored reply"),
    ]


# -- neon glass look --------------------------------------------------


def test_prefill_puts_text_without_sending(qtbot, tmp_path, monkeypatch) -> None:
    page = _page(qtbot, tmp_path)
    page.composer.setPlainText("old")
    # Offscreen has no window activation, so record the focus request instead.
    focused: list[bool] = []
    monkeypatch.setattr(page.composer, "setFocus", lambda *args: focused.append(True))

    page.prefill("Try this instead")

    assert page.composer.toPlainText() == "Try this instead"
    assert page.composer.textCursor().position() == len("Try this instead")
    assert focused, "prefill must focus the composer"
    assert page.bubbles() == []
    assert not page.is_generating


def test_prefill_replaces_and_moves_cursor_to_end(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.prefill("short")
    page.composer.textCursor().setPosition(0)
    page.prefill("a much longer prompt")

    cursor = page.composer.textCursor()
    assert cursor.position() == len("a much longer prompt")


def test_bubbles_use_neon_object_names(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    user = page._rows[0].findChild(MessageBubble)
    assistant = page._rows[1].findChild(MessageBubble)
    assert user.objectName() == "bubbleUserNeo"
    assert assistant.objectName() == "bubbleAssistantNeo"


def test_assistant_bubble_has_creation_timestamp(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assistant = page._rows[1].findChild(MessageBubble)
    assert re.fullmatch(r"\d{1,2}:\d{2} [AP]M", assistant.time)
    time_label = assistant.findChild(QLabel, "bubbleTime")
    assert time_label is not None and time_label.text() == assistant.time


def test_user_bubble_shows_username_avatar(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    avatar = page._rows[0].findChild(QLabel, "avatarNeo")
    assert avatar is not None
    expected = (getpass.getuser().strip()[:1] or "U").upper()
    assert avatar.text() == expected


def test_send_button_morphs_to_stop_while_generating(qtbot, tmp_path) -> None:
    engine = GatedEngine()
    page = _page(qtbot, tmp_path, engine)

    assert page.send_button.property("state") != "stop"
    assert not page.send_button.icon().isNull()
    assert page.send_button.accessibleName() == "Send"

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: page.is_generating, timeout=2000)

    assert page.send_button.property("state") == "stop"
    assert page.send_button.accessibleName() == "Stop reply"

    engine.gate.set()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert page.send_button.property("state") != "stop"
    assert not page.send_button.icon().isNull()
    assert page.send_button.accessibleName() == "Send"


def test_status_chip_is_honest_about_health(qtbot, tmp_path) -> None:
    engine = FakeEngine()
    engine.health = lambda: {"ok": True, "models": ["qwen3.5-2b-FLM"]}
    page = _page(qtbot, tmp_path, engine)

    chip = page.findChild(QLabel, "neoChip")
    qtbot.waitUntil(lambda: chip.text() == "Online", timeout=5000)
    assert chip.property("state") == "ok"

    engine.health = lambda: {"ok": False, "error": "Lemonade is not running"}
    page.refresh_health()
    qtbot.waitUntil(lambda: chip.text() == "Offline", timeout=5000)
    assert chip.property("state") == "error"
    assert "Lemonade is not running" in chip.toolTip()


def test_status_chip_offline_when_engine_and_cloud_off(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path, settings=FakeSettings(**{"engine.enabled": False}))

    chip = page.findChild(QLabel, "neoChip")
    qtbot.waitUntil(lambda: chip.text() == "Offline", timeout=5000)
    assert chip.property("state") == "error"


def test_background_constructs_without_asset_file(qtbot, tmp_path, monkeypatch) -> None:
    import app.ui.widgets.glass as glass

    monkeypatch.setattr(
        glass, "asset_path", lambda _name: tmp_path / "definitely-missing.png"
    )

    bg = BackgroundWidget(None)

    assert not bg.has_photo()  # no photo: the painted navy fallback is used
    page = _page(qtbot, tmp_path)
    assert isinstance(page._bg, BackgroundWidget)


def test_empty_state_visible_only_without_messages(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)
    empty = page.findChild(QWidget, "emptyNeo")

    assert empty is not None and empty.isVisible()

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    assert not empty.isVisible()

    page.new_chat(ask=False)
    assert empty.isVisible()


# -- mockup shell (neon frame, header, avatars, timestamps) -----------


def test_chat_header_has_avatar_brand_clock_and_wifi(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    assert page.findChild(QFrame, "neonFrame") is not None
    assert page.findChild(QWidget, "mayaAvatar") is not None
    assert page.findChild(QWidget, "wifiBadge") is not None
    assert page.findChild(QLabel, "chatBrand") is not None
    assert page._page_clock.objectName() == "pageClock"
    assert re.search(r"\d{1,2}:\d{2} [AP]M", page._page_clock.text())
    assert page._mic_button.objectName() == "composerMic"


def test_user_bubble_has_timestamp_and_check_mark(qtbot, tmp_path) -> None:
    page = _page(qtbot, tmp_path)

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)

    user = page._rows[0].findChild(MessageBubble)
    assert re.fullmatch(r"\d{1,2}:\d{2} [AP]M", user.time)
    time_label = user.findChild(QLabel, "bubbleTime")
    assert time_label is not None and time_label.isVisible()
    check = user.findChild(QLabel, "bubbleCheck")
    assert check is not None and check.text() == "✓✓" and check.isVisible()

    assistant = page._rows[1].findChild(MessageBubble)
    assert assistant.findChild(QLabel, "bubbleCheck").isHidden()


# -- chat model selector (FLM / MAYA 3.0.0 / MAYA 3.1.0) --------------


class SwitchEngine(FakeEngine):
    """Fake engine with switch_model + controllable health/switch behaviour."""

    def __init__(self, health_model: str = "maya-4b-GGUF") -> None:
        super().__init__(chunks=["ok"])
        self.health_model = health_model
        self.model = health_model
        self.hardware = "gpu"
        self.switch_calls: list[tuple[str, str]] = []
        self.switch_threads: list[str] = []
        self.switch_gate: threading.Event | None = None
        self.switch_error: Exception | None = None

    def health(self):
        return {
            "ok": True,
            "models": [self.health_model],
            "engine_model": self.health_model,
        }

    def switch_model(self, hardware: str, model: str):
        self.switch_calls.append((hardware, model))
        self.switch_threads.append(threading.current_thread().name)
        if self.switch_gate is not None:
            self.switch_gate.wait(5)
        if self.switch_error is not None:
            raise self.switch_error
        self.hardware = hardware
        self.model = model
        self.health_model = model
        return {
            "ready": True,
            "requested": hardware,
            "model": model,
            "device": "npu" if hardware == "npu" else "gpu",
        }


def _model_repo(
    tmp_path: Path,
    *,
    hardware: str = "gpu",
    model: str = "maya-4b-GGUF",
    npu_model: str = "maya-4b-FLM",
    enabled: bool = True,
) -> SettingsRepository:
    path = tmp_path / "settings.yaml"
    path.write_text(
        "engine:\n"
        f"  enabled: {'true' if enabled else 'false'}\n"
        "  host: http://localhost:13305\n"
        f"  hardware: {hardware}\n"
        f"  model: {model}\n"
        f"  npu_model: {npu_model}\n",
        encoding="utf-8",
    )
    return SettingsRepository(path, tmp_path / "backups")


def _model_page(
    qtbot, tmp_path: Path, engine: SwitchEngine, repo: SettingsRepository
) -> ChatPage:
    chat = ChatService(
        engine,
        tmp_path / "chat_history.json",
        persona_loader=lambda name: f"PROMPT:{name}",
        settings=repo,
    )
    page = ChatPage(chat, chat.engine, repository=repo)
    qtbot.addWidget(page)
    page.show()
    return page


def test_model_selector_lists_flm_and_both_maya_versions(qtbot, tmp_path) -> None:
    repo = _model_repo(tmp_path, hardware="npu")
    page = _model_page(qtbot, tmp_path, SwitchEngine("maya-4b-FLM"), repo)

    combo = page.model_combo
    assert [combo.itemData(i) for i in range(combo.count())] == [
        "flm",
        "3.0.0",
        "3.1.0",
    ]
    texts = [combo.itemText(i) for i in range(combo.count())]
    assert texts[0] == "FLM (NPU)"
    assert "3.0.0" in texts[1]
    assert "3.1.0" in texts[2]
    assert combo.currentData() == "flm"


@pytest.mark.parametrize(
    ("hardware", "model", "expected_key", "health_model"),
    [
        ("npu", "maya-4b-GGUF", "flm", "maya-4b-FLM"),
        ("gpu", "maya-4b-GGUF", "3.0.0", "maya-4b-GGUF"),
        ("gpu", "maya-4b-v3-GGUF", "3.1.0", "maya-4b-v3-GGUF"),
    ],
)
def test_model_selector_defaults_from_settings(
    qtbot, tmp_path, hardware, model, expected_key, health_model
) -> None:
    repo = _model_repo(tmp_path, hardware=hardware, model=model)
    page = _model_page(qtbot, tmp_path, SwitchEngine(health_model), repo)

    assert page.model_combo.currentData() == expected_key


def test_selecting_310_switches_persists_and_updates_label(qtbot, tmp_path) -> None:
    repo = _model_repo(tmp_path, hardware="gpu", model="maya-4b-GGUF")
    engine = SwitchEngine("maya-4b-GGUF")
    page = _model_page(qtbot, tmp_path, engine, repo)
    changed: list[dict] = []
    page.model_changed.connect(changed.append)

    combo = page.model_combo
    combo.setCurrentIndex(combo.findData("3.1.0"))
    qtbot.waitUntil(
        lambda: page._active_model_key == "3.1.0" and combo.isEnabled(), timeout=5000
    )

    assert engine.switch_calls == [("gpu", "maya-4b-v3-GGUF")]
    assert repo.get("engine.hardware") == "gpu"
    assert repo.get("engine.model") == "maya-4b-v3-GGUF"
    assert repo.get("engine.npu_model") == "maya-4b-FLM"
    assert combo.currentData() == "3.1.0"
    assert "maya-4b-v3-GGUF" in page._model_label.text()
    assert any(item.get("engine.model") == "maya-4b-v3-GGUF" for item in changed)
    assert page.banner_text == ""


def test_selecting_flm_persists_npu_model_and_keeps_gguf_choice(qtbot, tmp_path) -> None:
    repo = _model_repo(tmp_path, hardware="gpu", model="maya-4b-v3-GGUF")
    engine = SwitchEngine("maya-4b-v3-GGUF")
    page = _model_page(qtbot, tmp_path, engine, repo)

    combo = page.model_combo
    combo.setCurrentIndex(combo.findData("flm"))
    qtbot.waitUntil(
        lambda: page._active_model_key == "flm" and combo.isEnabled(), timeout=5000
    )

    assert engine.switch_calls == [("npu", "maya-4b-FLM")]
    assert repo.get("engine.hardware") == "npu"
    assert repo.get("engine.npu_model") == "maya-4b-FLM"
    assert repo.get("engine.model") == "maya-4b-v3-GGUF"
    assert combo.currentData() == "flm"
    assert "maya-4b-FLM" in page._model_label.text()


def test_model_switch_shows_loading_state_off_ui_thread(qtbot, tmp_path) -> None:
    repo = _model_repo(tmp_path, hardware="gpu", model="maya-4b-GGUF")
    engine = SwitchEngine("maya-4b-GGUF")
    engine.switch_gate = threading.Event()
    page = _model_page(qtbot, tmp_path, engine, repo)

    combo = page.model_combo
    combo.setCurrentIndex(combo.findData("3.1.0"))

    assert not combo.isEnabled()
    assert "Loading" in page._model_label.text()
    assert "maya-4b-v3-GGUF" in page.banner_text
    qtbot.waitUntil(lambda: len(engine.switch_calls) == 1, timeout=5000)
    assert engine.switch_calls == [("gpu", "maya-4b-v3-GGUF")]
    assert engine.switch_threads == ["maya-model-switch"]
    assert not combo.isEnabled()
    # The window stays responsive while the worker waits on a slow load.
    page.composer.setPlainText("still responsive")
    assert page.composer.toPlainText() == "still responsive"
    assert page._banner.property("state") == "info"

    engine.switch_gate.set()
    qtbot.waitUntil(
        lambda: page._active_model_key == "3.1.0" and combo.isEnabled(), timeout=5000
    )


def test_model_switch_failure_reverts_selector_and_keeps_settings(qtbot, tmp_path) -> None:
    repo = _model_repo(tmp_path, hardware="gpu", model="maya-4b-GGUF")
    engine = SwitchEngine("maya-4b-GGUF")
    engine.switch_error = RuntimeError("model not downloaded")
    page = _model_page(qtbot, tmp_path, engine, repo)
    changed: list[dict] = []
    page.model_changed.connect(changed.append)

    combo = page.model_combo
    combo.setCurrentIndex(combo.findData("3.1.0"))
    qtbot.waitUntil(lambda: "Could not load" in page.banner_text, timeout=5000)

    assert combo.currentData() == "3.0.0"
    assert page._active_model_key == "3.0.0"
    assert combo.isEnabled()
    assert repo.get("engine.hardware") == "gpu"
    assert repo.get("engine.model") == "maya-4b-GGUF"
    assert changed == []
    assert engine.switch_calls == [("gpu", "maya-4b-v3-GGUF")]
    assert "model not downloaded" in page.banner_text


def test_model_choice_with_engine_off_saves_without_switching(qtbot, tmp_path) -> None:
    repo = _model_repo(tmp_path, hardware="gpu", model="maya-4b-GGUF", enabled=False)
    engine = SwitchEngine("maya-4b-GGUF")
    page = _model_page(qtbot, tmp_path, engine, repo)

    combo = page.model_combo
    combo.setCurrentIndex(combo.findData("3.1.0"))

    assert engine.switch_calls == []
    assert repo.get("engine.hardware") == "gpu"
    assert repo.get("engine.model") == "maya-4b-v3-GGUF"
    assert page._active_model_key == "3.1.0"
    assert combo.currentData() == "3.1.0"
    assert "saved" in page.banner_text.lower()
    assert page._banner.property("state") == "info"


def test_model_selector_disabled_while_generating(qtbot, tmp_path) -> None:
    engine = GatedEngine()
    page = _page(qtbot, tmp_path, engine)

    page.composer.setPlainText("hi")
    page.send()
    qtbot.waitUntil(lambda: page.is_generating, timeout=2000)
    assert not page.model_combo.isEnabled()

    engine.gate.set()
    qtbot.waitUntil(lambda: not page.is_generating, timeout=5000)
    assert page.model_combo.isEnabled()

