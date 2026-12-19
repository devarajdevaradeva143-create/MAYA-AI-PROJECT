"""Emergency mode tests (isolated store, mocked sound/toast, no real alerts)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import emergency


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    path = tmp_path / "state" / "emergency_contacts.json"
    monkeypatch.setenv(emergency.ENV_EMERGENCY_STORE, str(path))
    return path


def test_contact_crud_and_validation() -> None:
    assert emergency.list_contacts() == []
    amma = emergency.add_contact("Amma", "+91 98765 43210", "Home")
    assert amma["name"] == "Amma" and amma["phone"] == "+91 98765 43210"
    assert amma["note"] == "Home" and amma["id"]

    doctor = emergency.add_contact("Doctor", "108")
    assert doctor["name"] == "Doctor" and doctor["phone"] == "108"
    contacts = emergency.list_contacts()
    assert [item["name"] for item in contacts] == ["Amma", "Doctor"]
    assert contacts[0]["phone"] == "+91 98765 43210"

    with pytest.raises(ValueError, match="already exists"):
        emergency.add_contact("amma", "12345")
    with pytest.raises(ValueError, match="name is required"):
        emergency.add_contact("  ", "12345")
    with pytest.raises(ValueError, match="phone is required"):
        emergency.add_contact("Bob", "   ")
    with pytest.raises(ValueError, match="at least 3 digits"):
        emergency.add_contact("Bob", "12")
    with pytest.raises(ValueError, match="may only contain"):
        emergency.add_contact("Bob", "12a45")
    with pytest.raises(ValueError, match="too long"):
        emergency.add_contact("x" * 100, "12345")

    removed = emergency.remove_contact("doctor")
    assert removed["name"] == "Doctor"
    assert [item["name"] for item in emergency.list_contacts()] == ["Amma"]
    removed_by_id = emergency.remove_contact(amma["id"])
    assert removed_by_id["name"] == "Amma"
    assert emergency.list_contacts() == []
    with pytest.raises(ValueError, match="contact not found"):
        emergency.remove_contact("Nobody")
    with pytest.raises(ValueError, match="name is required"):
        emergency.remove_contact("  ")


def test_corrupt_store_is_ignored(store) -> None:
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text("not json", encoding="utf-8")
    assert emergency.list_contacts() == []
    contact = emergency.add_contact("Amma", "12345")
    assert emergency.list_contacts()[0]["id"] == contact["id"]


def test_build_emergency_card_with_contacts_message_and_default() -> None:
    emergency.add_contact("Amma", "+91 98765 43210", "Home")
    card = emergency.build_emergency_card("Need help at home")
    assert card["title"] == "EMERGENCY"
    assert card["message"] == "Need help at home"
    assert card["timestamp"]
    assert card["contacts"] == [
        {"name": "Amma", "phone": "+91 98765 43210", "note": "Home"}
    ]
    text = card["text"]
    assert "=== EMERGENCY ALERT ===" in text
    assert "Message: Need help at home" in text
    assert "Amma: +91 98765 43210" in text and "(Home)" in text
    assert "No SMS or calls were sent automatically." in text
    assert card["timestamp"] in text

    default = emergency.build_emergency_card("   ")
    assert default["message"] == "Emergency alert from Maya AI."
    default["contacts"] = []
    assert emergency.render_emergency_card(default).count("no emergency contacts saved") == 1


def test_trigger_alert_permission_denied_does_nothing(monkeypatch) -> None:
    prompts = []

    def deny(action, item):
        prompts.append((action, item))
        return False

    monkeypatch.setattr(emergency, "_ask_permission", deny)
    monkeypatch.setattr(emergency, "_play_alert_sound", lambda: pytest.fail("no sound"))
    monkeypatch.setattr(emergency, "_show_windows_toast", lambda *a: pytest.fail("no toast"))

    result = emergency.trigger_alert("private-location-42")
    assert result == {"ok": False, "cancelled": True, "error": "Cancelled"}
    assert prompts == [
        (
            "Trigger emergency alert",
            "show emergency card, play short alarm sound, show Windows notification (no SMS/calls)",
        )
    ]
    assert "private-location-42" not in prompts[0][1]
    assert emergency.list_contacts() == []


def test_trigger_alert_success_calls_sound_and_toast(monkeypatch) -> None:
    emergency.add_contact("Amma", "12345")
    prompts = []
    sound_calls = []
    toast_calls = []

    def allow(action, item):
        prompts.append((action, item))
        return True

    monkeypatch.setattr(emergency, "_ask_permission", allow)
    monkeypatch.setattr(
        emergency, "_play_alert_sound", lambda: sound_calls.append(1) or {"ok": True, "error": ""}
    )
    monkeypatch.setattr(
        emergency,
        "_show_windows_toast",
        lambda title, msg: toast_calls.append((title, msg)) or {"ok": True, "error": ""},
    )

    result = emergency.trigger_alert("Help me", sound=True, notify=True)
    assert result["ok"] is True and result["cancelled"] is False
    assert "Help me" in result["card_text"]
    assert "Amma: 12345" in result["card_text"]
    assert result["sound"] == {"ok": True, "error": ""}
    assert result["notify"] == {"ok": True, "error": ""}
    assert len(sound_calls) == 1
    assert toast_calls and toast_calls[0][0] == "Maya AI Emergency"
    assert "Help me" in toast_calls[0][1]
    assert "Help me" not in prompts[0][1]

    result = emergency.trigger_alert("Card only", sound=False, notify=False)
    assert result["sound"] is None and result["notify"] is None
    assert len(sound_calls) == 1 and len(toast_calls) == 1
    assert "only" in prompts[1][1] or "(no SMS/calls)" in prompts[1][1]


def test_trigger_alert_reports_optional_component_failures(monkeypatch) -> None:
    monkeypatch.setattr(emergency, "_ask_permission", lambda action, item: True)
    monkeypatch.setattr(
        emergency, "_play_alert_sound", lambda: {"ok": False, "error": "no audio device"}
    )

    def boom(title, msg):
        raise RuntimeError("toast blocked")

    monkeypatch.setattr(emergency, "_show_windows_toast", boom)
    result = emergency.trigger_alert("Hello", sound=True, notify=True)
    assert result["ok"] is True and result["card"]["message"] == "Hello"
    assert result["sound"] == {"ok": False, "error": "no audio device"}
    assert result["notify"] == {"ok": False, "error": "toast blocked"}


def test_play_alert_sound_non_windows_and_winsound(monkeypatch) -> None:
    monkeypatch.setattr(emergency.os, "name", "posix")
    assert "Windows" in emergency._play_alert_sound()["error"]

    monkeypatch.setattr(emergency.os, "name", "nt")
    beeps = []

    class FakeWinsound:
        @staticmethod
        def Beep(freq, duration):
            beeps.append((freq, duration))

    monkeypatch.setitem(__import__("sys").modules, "winsound", FakeWinsound)
    result = emergency._play_alert_sound()
    assert result == {"ok": True, "error": ""}
    assert beeps == list(emergency.SOUND_BEEPS)

    class BrokenWinsound:
        @staticmethod
        def Beep(freq, duration):
            raise RuntimeError("speaker unavailable")

    monkeypatch.setitem(__import__("sys").modules, "winsound", BrokenWinsound)
    result = emergency._play_alert_sound()
    assert result["ok"] is False and "speaker unavailable" in result["error"]


def test_show_windows_toast_non_windows_and_subprocess(monkeypatch) -> None:
    monkeypatch.setattr(emergency.os, "name", "posix")
    assert "Windows" in emergency._show_windows_toast("T", "M")["error"]

    monkeypatch.setattr(emergency.os, "name", "nt")
    calls = []

    def ok_run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(emergency.subprocess, "run", ok_run)
    result = emergency._show_windows_toast("Maya <AI>", "Help & 'stay' safe")
    assert result == {"ok": True, "error": ""}
    assert calls[0][0] == "powershell" and "CreateToastNotifier" in calls[0][-1]
    assert "FromBase64String" in calls[0][-1]

    monkeypatch.setattr(
        emergency.subprocess,
        "run",
        lambda args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="toast blocked"),
    )
    failed = emergency._show_windows_toast("T", "M")
    assert failed["ok"] is False and "toast blocked" in failed["error"]

    def timeout(args, **kwargs):
        raise emergency.subprocess.TimeoutExpired(args, 1)

    monkeypatch.setattr(emergency.subprocess, "run", timeout)
    assert emergency._show_windows_toast("T", "M")["ok"] is False


def test_cli_contacts_add_list_remove() -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli.main, ["emergency", "contact", "add", "Amma", "+91 98765 43210", "--note", "Home"]
    )
    assert result.exit_code == 0, result.output
    assert "Saved emergency contact: Amma (+91 98765 43210)" in result.output

    result = runner.invoke(cli.main, ["emergency", "contact", "add", "Amma", "12345"])
    assert result.exit_code != 0 and "already exists" in result.output

    result = runner.invoke(cli.main, ["emergency", "contact", "list"])
    assert result.exit_code == 0, result.output
    assert "Amma" in result.output and "+91 98765 43210" in result.output
    assert "Home" in result.output

    result = runner.invoke(cli.main, ["emergency", "contact", "remove", "Amma"], input="n\n")
    assert result.exit_code == 0 and "Cancelled" in result.output
    assert len(emergency.list_contacts()) == 1

    result = runner.invoke(cli.main, ["emergency", "contact", "remove", "Amma", "--yes"])
    assert result.exit_code == 0, result.output
    assert "Removed emergency contact: Amma" in result.output

    result = runner.invoke(cli.main, ["emergency", "contact", "remove", "Amma", "--yes"])
    assert result.exit_code != 0 and "contact not found" in result.output

    result = runner.invoke(cli.main, ["emergency", "contact", "list"])
    assert result.exit_code == 0 and "No emergency contacts saved." in result.output


def test_cli_alert_cancel_allow_and_flags(monkeypatch) -> None:
    emergency.add_contact("Amma", "12345")
    calls = []
    monkeypatch.setattr(emergency, "_play_alert_sound", lambda: calls.append("sound") or {"ok": True, "error": ""})
    monkeypatch.setattr(
        emergency,
        "_show_windows_toast",
        lambda title, msg: calls.append("toast") or {"ok": True, "error": ""},
    )
    runner = CliRunner()

    result = runner.invoke(
        cli.main, ["emergency", "alert", "--message", "Need help"], input="n\n"
    )
    assert result.exit_code == 0, result.output
    assert "Cancelled" in result.output
    assert calls == []
    assert "Need help" not in result.output.split("Cancelled")[0]

    result = runner.invoke(
        cli.main, ["emergency", "alert", "--message", "Need help"], input="y\n"
    )
    assert result.exit_code == 0, result.output
    assert "=== EMERGENCY ALERT ===" in result.output
    assert "Message: Need help" in result.output
    assert "Amma: 12345" in result.output
    assert "No SMS or calls were sent automatically." in result.output
    assert "Sound played." in result.output
    assert "Windows notification shown." in result.output
    assert calls == ["sound", "toast"]

    calls.clear()
    result = runner.invoke(
        cli.main,
        ["emergency", "alert", "--message", "Card only", "--no-sound", "--no-notify"],
        input="y\n",
    )
    assert result.exit_code == 0, result.output
    assert "Message: Card only" in result.output
    assert calls == []
    assert "Sound played." not in result.output
    assert "Windows notification shown." not in result.output


def test_cli_alert_component_failures(monkeypatch) -> None:
    monkeypatch.setattr(emergency, "_ask_permission", lambda action, item: True)
    monkeypatch.setattr(
        emergency, "_play_alert_sound", lambda: {"ok": False, "error": "no speaker"}
    )
    monkeypatch.setattr(
        emergency, "_show_windows_toast", lambda title, msg: {"ok": False, "error": "not allowed"}
    )
    result = CliRunner().invoke(cli.main, ["emergency", "alert", "--message", "Hi"])
    assert result.exit_code == 0, result.output
    assert "Sound unavailable: no speaker" in result.output
    assert "Windows notification unavailable: not allowed" in result.output
