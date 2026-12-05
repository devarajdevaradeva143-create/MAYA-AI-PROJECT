"""Regression tests for confirmation gates on important/destructive actions.

Rule (AGENTS.md): destructive or important actions need explicit permission.
These tests pin the behaviour: declining the prompt aborts the command and the
action function is never called.
"""

from __future__ import annotations

import pytest
from click.testing import CliRunner

from custom import cli


@pytest.fixture(autouse=True)
def _isolated_stores(tmp_path, monkeypatch):
    """Never touch the real security/devices/audit stores."""
    monkeypatch.setenv("MAYA_SECURITY_STORE", str(tmp_path / "security.json"))
    monkeypatch.setenv("MAYA_DEVICES_STORE", str(tmp_path / "devices.json"))
    monkeypatch.setenv("MAYA_BIOMETRICS_STORE", str(tmp_path / "biometrics.json"))
    monkeypatch.setenv("MAYA_AUDIT_LOG", str(tmp_path / "audit.log"))
    monkeypatch.setenv("MAYA_ENV_FILE", str(tmp_path / "nope.env"))
    monkeypatch.delenv("MAYA_CLOUD_KEY", raising=False)


def test_devices_revoke_declined_does_not_revoke(monkeypatch) -> None:
    from custom.tools import devices

    called: list[str] = []
    monkeypatch.setattr(
        devices, "revoke_device", lambda name: called.append(name) or {"ok": True}
    )

    result = CliRunner().invoke(cli.main, ["devices", "revoke", "phone"], input="n\n")

    assert result.exit_code != 0
    assert called == []


def test_devices_revoke_accepted_revokes(monkeypatch) -> None:
    from custom.tools import devices

    called: list[str] = []
    monkeypatch.setattr(
        devices,
        "revoke_device",
        lambda name: called.append(name) or {"ok": True, "name": name},
    )

    result = CliRunner().invoke(cli.main, ["devices", "revoke", "phone"], input="y\n")

    assert result.exit_code == 0, result.output
    assert called == ["phone"]


def test_voice_reset_declined_keeps_data(monkeypatch) -> None:
    from custom.tools import biometrics

    called: list[bool] = []
    monkeypatch.setattr(biometrics, "voice_reset", lambda: called.append(True) or {"ok": True})

    result = CliRunner().invoke(cli.main, ["biometrics", "voice-reset"], input="n\n")

    assert result.exit_code != 0
    assert called == []


def test_voice_reset_yes_flag_skips_prompt(monkeypatch) -> None:
    from custom.tools import biometrics

    called: list[bool] = []
    monkeypatch.setattr(biometrics, "voice_reset", lambda: called.append(True) or {"ok": True})

    result = CliRunner().invoke(cli.main, ["biometrics", "voice-reset", "--yes"])

    assert result.exit_code == 0, result.output
    assert called == [True]


def test_ask_confirmation_defaults_to_no_on_error(monkeypatch) -> None:
    import click

    from custom import intelligence_bridge

    def boom(*args, **kwargs):
        raise RuntimeError("no tty")

    monkeypatch.setattr(click, "confirm", boom)
    assert intelligence_bridge._ask_confirmation("Proceed?") is False


def test_ask_confirmation_returns_user_choice(monkeypatch) -> None:
    import click

    from custom import intelligence_bridge

    monkeypatch.setattr(click, "confirm", lambda *a, **k: True)
    assert intelligence_bridge._ask_confirmation("Proceed?") is True
