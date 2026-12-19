"""Password vault tests (isolated store, low KDF iterations for speed)."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import biometrics, clipboard, clipboard_autoclear, password_vault


@pytest.fixture(autouse=True)
def vault_env(tmp_path, monkeypatch):
    path = tmp_path / "state" / "vault.json"
    monkeypatch.setenv(password_vault.ENV_VAULT_STORE, str(path))
    monkeypatch.setattr(password_vault, "KDF_ITERATIONS", 2_000)
    return path


MASTER = "correct horse battery staple"


def _seed(path=None):
    vault = password_vault.init_vault(MASTER)
    password_vault.add_entry(
        vault, "GitHub", "gh-secret-123!", username="devar", note="work"
    )
    password_vault.add_entry(vault, "Bank", "bank-secret-456!")
    password_vault.save_vault(vault, MASTER)
    return vault


def test_roundtrip_crud_and_envelope_contains_only_ciphertext(vault_env) -> None:
    assert password_vault.vault_exists() is False
    _seed()
    assert password_vault.vault_exists() is True

    raw = vault_env.read_text(encoding="utf-8")
    envelope = json.loads(raw)
    assert envelope["format"] == "maya-vault" and envelope["version"] == 1
    assert envelope["kdf"]["algorithm"] == "PBKDF2-HMAC-SHA256"
    assert envelope["kdf"]["iterations"] == 2_000
    assert envelope["cipher"]["algorithm"] == "AES-256-GCM"
    assert set(envelope) == {"format", "version", "kdf", "cipher", "ciphertext"}
    for secret in ("GitHub", "Bank", "devar", "gh-secret-123!", "bank-secret-456!"):
        assert secret not in raw
    assert "entries" not in raw

    unlocked = password_vault.unlock_vault(MASTER)
    assert [entry["name"] for entry in unlocked["entries"]] == ["GitHub", "Bank"]
    github = password_vault.get_entry(unlocked, "github")
    assert github is not None
    assert github["username"] == "devar"
    assert github["password"] == "gh-secret-123!"
    assert github["note"] == "work"
    assert github["created_at"] and github["updated_at"]
    assert password_vault.get_entry(unlocked, "missing") is None

    summaries = password_vault.list_entries(unlocked)
    assert [item["name"] for item in summaries] == ["Bank", "GitHub"]
    for item in summaries:
        assert "password" not in item
    assert "bank-secret-456!" not in repr(summaries)
    assert "gh-secret-123!" not in repr(summaries)

    removed = password_vault.remove_entry(unlocked, "BANK")
    assert removed["name"] == "Bank"
    with pytest.raises(password_vault.VaultError, match="entry not found"):
        password_vault.remove_entry(unlocked, "Bank")
    password_vault.save_vault(unlocked, MASTER)
    assert [item["name"] for item in password_vault.list_entries(password_vault.unlock_vault(MASTER))] == ["GitHub"]


def test_wrong_password_and_tamper_share_generic_error(vault_env) -> None:
    _seed()
    with pytest.raises(password_vault.VaultError) as wrong:
        password_vault.unlock_vault("wrong password")
    assert str(wrong.value) == password_vault.WRONG_PASSWORD_MESSAGE

    envelope = json.loads(vault_env.read_text(encoding="utf-8"))
    tampered = dict(envelope)
    tampered["ciphertext"] = envelope["ciphertext"][:-4] + "AAAA"
    vault_env.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(password_vault.VaultError) as bad_tag:
        password_vault.unlock_vault(MASTER)
    assert str(bad_tag.value) == password_vault.WRONG_PASSWORD_MESSAGE

    for broken in (
        "not json",
        "[]",
        json.dumps({**envelope, "version": 2}),
        json.dumps({**envelope, "kdf": {**envelope["kdf"], "iterations": 1}}),
        json.dumps({**envelope, "kdf": {**envelope["kdf"], "algorithm": "MD5"}}),
        json.dumps({**envelope, "cipher": {**envelope["cipher"], "nonce": "!!!"}}),
        json.dumps({**envelope, "ciphertext": ""}),
    ):
        vault_env.write_text(broken, encoding="utf-8")
        with pytest.raises(password_vault.VaultError) as exc:
            password_vault.unlock_vault(MASTER)
        assert str(exc.value) == password_vault.WRONG_PASSWORD_MESSAGE


def test_missing_vault_and_init_refuses_overwrite(vault_env) -> None:
    assert password_vault.vault_exists() is False
    with pytest.raises(password_vault.VaultError, match="Vault not found"):
        password_vault.unlock_vault(MASTER)
    with pytest.raises(password_vault.VaultError, match="master password is required"):
        password_vault.init_vault("")
    password_vault.init_vault(MASTER)
    with pytest.raises(password_vault.VaultError, match="already exists"):
        password_vault.init_vault(MASTER)
    assert password_vault.unlock_vault(MASTER) == {"entries": []}


def test_save_rotates_salt_nonce_and_change_master_password(vault_env) -> None:
    vault = password_vault.init_vault(MASTER)
    first = json.loads(vault_env.read_text(encoding="utf-8"))
    password_vault.save_vault(vault, MASTER)
    second = json.loads(vault_env.read_text(encoding="utf-8"))
    assert first["kdf"]["salt"] != second["kdf"]["salt"]
    assert first["cipher"]["nonce"] != second["cipher"]["nonce"]
    assert first["ciphertext"] != second["ciphertext"]

    password_vault.add_entry(vault, "Mail", "mail-secret")
    password_vault.save_vault(vault, MASTER)
    password_vault.change_master_password(MASTER, "new master password")
    with pytest.raises(password_vault.VaultError) as exc:
        password_vault.unlock_vault(MASTER)
    assert str(exc.value) == password_vault.WRONG_PASSWORD_MESSAGE
    assert password_vault.get_entry(
        password_vault.unlock_vault("new master password"), "mail"
    )["password"] == "mail-secret"
    with pytest.raises(password_vault.VaultError) as wrong_old:
        password_vault.change_master_password("wrong", "another")
    assert str(wrong_old.value) == password_vault.WRONG_PASSWORD_MESSAGE


def test_entry_validation_and_generate_password() -> None:
    vault = {"entries": []}
    with pytest.raises(password_vault.VaultError, match="name is required"):
        password_vault.add_entry(vault, "  ", "pw")
    with pytest.raises(password_vault.VaultError, match="password is required"):
        password_vault.add_entry(vault, "Site", "")
    with pytest.raises(password_vault.VaultError, match="too long"):
        password_vault.add_entry(vault, "x" * 101, "pw")
    password_vault.add_entry(vault, "Site", "pw")
    with pytest.raises(password_vault.VaultError, match="already exists"):
        password_vault.add_entry(vault, "site", "pw2")
    with pytest.raises(password_vault.VaultError, match="Invalid vault"):
        password_vault.add_entry({}, "Site", "pw")
    with pytest.raises(password_vault.VaultError, match="Invalid vault"):
        password_vault.list_entries({})
    with pytest.raises(password_vault.VaultError, match="Invalid vault"):
        password_vault.remove_entry({}, "Site")

    generated = {password_vault.generate_password() for _ in range(30)}
    assert len(generated) == 30
    for password in generated:
        assert len(password) == password_vault.GENERATED_LENGTH
        assert any(c.islower() for c in password)
        assert any(c.isupper() for c in password)
        assert any(c.isdigit() for c in password)
        assert any(c in "!@#$%^&*-_=+" for c in password)
    with pytest.raises(ValueError, match="at least 8"):
        password_vault.generate_password(7)
    with pytest.raises(ValueError, match="whole number"):
        password_vault.generate_password("long")


def test_cli_init_add_list_generate_and_secret_not_echoed(monkeypatch) -> None:
    runner = CliRunner()
    monkeypatch.setattr(
        password_vault, "generate_password", lambda length=20: "GEN-strong-123456789"
    )

    result = runner.invoke(
        cli.main, ["vault", "init"], input=f"{MASTER}\n{MASTER}\n"
    )
    assert result.exit_code == 0, result.output
    assert "Vault created." in result.output
    assert MASTER not in result.output

    result = runner.invoke(
        cli.main,
        ["vault", "add", "GitHub", "--username", "devar"],
        input=f"{MASTER}\ngh-secret-123!\ngh-secret-123!\n",
    )
    assert result.exit_code == 0, result.output
    assert "Saved vault entry: GitHub (username: devar)" in result.output
    assert MASTER not in result.output and "gh-secret-123!" not in result.output

    result = runner.invoke(
        cli.main, ["vault", "add", "Generated", "--generate"], input=f"{MASTER}\n"
    )
    assert result.exit_code == 0, result.output
    assert "Generated a 20-character password for Generated." in result.output
    assert "GEN-strong-123456789" not in result.output
    assert MASTER not in result.output

    result = runner.invoke(cli.main, ["vault", "list"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Vault entries (2):" in result.output
    assert "GitHub" in result.output and "username: devar" in result.output
    assert "Generated" in result.output
    assert "gh-secret-123!" not in result.output and "GEN-strong-123456789" not in result.output
    assert MASTER not in result.output

    result = runner.invoke(
        cli.main, ["vault", "add", "GitHub", "--generate"], input=f"{MASTER}\n"
    )
    assert result.exit_code != 0 and "already exists" in result.output

    result = runner.invoke(
        cli.main, ["vault", "init"], input=f"{MASTER}\n{MASTER}\n"
    )
    assert result.exit_code != 0 and "Vault already exists" in result.output


def test_cli_init_empty_and_wrong_password_generic() -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["vault", "init"], input="\n\n")
    assert result.exit_code != 0 and "master password is required" in result.output
    assert not password_vault.vault_exists()

    _seed()
    wrong = "bad-entry-pass-xyz"
    result = runner.invoke(cli.main, ["vault", "list"], input=f"{wrong}\n")
    assert result.exit_code != 0
    assert password_vault.WRONG_PASSWORD_MESSAGE in result.output
    assert wrong not in result.output


def test_cli_get_show_and_default_copy_permission_gated(monkeypatch) -> None:
    _seed()
    runner = CliRunner()

    result = runner.invoke(cli.main, ["vault", "get", "GitHub", "--show"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Name: GitHub" in result.output
    assert "Username: devar" in result.output
    assert "Password: gh-secret-123!" in result.output
    assert MASTER not in result.output

    result = runner.invoke(
        cli.main, ["vault", "get", "GitHub", "--show", "--copy"], input=f"{MASTER}\n"
    )
    assert result.exit_code != 0 and "either --show or --copy" in result.output

    prompts = []
    writes = []
    scheduled = []
    monkeypatch.setattr(clipboard, "_ask_permission", lambda action, item: prompts.append((action, item)) or False)
    monkeypatch.setattr(clipboard, "_write_clipboard_raw", lambda text: writes.append(text))
    monkeypatch.setattr(
        clipboard_autoclear,
        "schedule_clear",
        lambda text, seconds: scheduled.append((text, seconds)) or True,
    )

    result = runner.invoke(cli.main, ["vault", "get", "GitHub"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Cancelled." in result.output
    assert "gh-secret-123!" not in result.output
    assert writes == []
    assert scheduled == []
    assert prompts == [("Write clipboard", "14 bytes")]
    assert "gh-secret-123!" not in prompts[0][1]

    monkeypatch.setattr(clipboard, "_ask_permission", lambda action, item: prompts.append((action, item)) or True)
    result = runner.invoke(cli.main, ["vault", "get", "GitHub"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Copied password for GitHub to clipboard." in result.output
    assert "Clipboard will be cleared in 30 seconds." in result.output
    assert writes == ["gh-secret-123!"]
    assert scheduled == [("gh-secret-123!", 30)]
    assert "gh-secret-123!" not in result.output

    result = runner.invoke(cli.main, ["vault", "get", "GitHub", "--copy"], input=f"{MASTER}\n")
    assert result.exit_code == 0 and writes[-1] == "gh-secret-123!"
    assert "gh-secret-123!" not in result.output

    result = runner.invoke(
        cli.main,
        ["vault", "get", "GitHub", "--clear-after", "5"],
        input=f"{MASTER}\n",
    )
    assert result.exit_code == 0, result.output
    assert scheduled[-1] == ("gh-secret-123!", 5)
    assert "Clipboard will be cleared in 5 seconds." in result.output

    result = runner.invoke(
        cli.main, ["vault", "get", "GitHub", "--no-clear"], input=f"{MASTER}\n"
    )
    assert result.exit_code == 0, result.output
    assert "Clipboard will be cleared" not in result.output
    assert len(scheduled) == 3

    result = runner.invoke(cli.main, ["vault", "get", "Missing"], input=f"{MASTER}\n")
    assert result.exit_code != 0 and "entry not found" in result.output


def test_cli_get_reports_autoclear_scheduling_failure(monkeypatch) -> None:
    _seed()
    monkeypatch.setattr(clipboard, "_ask_permission", lambda action, item: True)
    monkeypatch.setattr(clipboard, "_write_clipboard_raw", lambda text: None)
    monkeypatch.setattr(clipboard_autoclear, "schedule_clear", lambda text, seconds: False)
    result = CliRunner().invoke(cli.main, ["vault", "get", "GitHub"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Could not schedule clipboard auto-clear; clear it manually." in result.output
    assert "gh-secret-123!" not in result.output


def test_cli_clipboard_write_error(monkeypatch) -> None:
    _seed()
    monkeypatch.setattr(clipboard, "_ask_permission", lambda action, item: True)

    def broken_write(text):
        raise RuntimeError("clipboard unavailable")

    monkeypatch.setattr(clipboard, "_write_clipboard_raw", broken_write)
    result = CliRunner().invoke(cli.main, ["vault", "get", "GitHub"], input=f"{MASTER}\n")
    assert result.exit_code != 0 and "clipboard unavailable" in result.output
    assert "gh-secret-123!" not in result.output


def test_cli_remove_confirmation_and_change_password() -> None:
    _seed()
    runner = CliRunner()

    result = runner.invoke(cli.main, ["vault", "remove", "Bank"], input=f"{MASTER}\nn\n")
    assert result.exit_code == 0, result.output
    assert "Cancelled." in result.output
    assert password_vault.get_entry(password_vault.unlock_vault(MASTER), "Bank") is not None

    result = runner.invoke(
        cli.main, ["vault", "remove", "Bank", "--yes"], input=f"{MASTER}\n"
    )
    assert result.exit_code == 0, result.output
    assert "Removed vault entry: Bank" in result.output
    assert "bank-secret-456!" not in result.output
    assert password_vault.get_entry(password_vault.unlock_vault(MASTER), "Bank") is None

    result = runner.invoke(
        cli.main, ["vault", "remove", "Missing", "--yes"], input=f"{MASTER}\n"
    )
    assert result.exit_code != 0 and "entry not found" in result.output

    new_master = "brand new master"
    result = runner.invoke(
        cli.main,
        ["vault", "change-password"],
        input=f"{MASTER}\n{new_master}\n{new_master}\n",
    )
    assert result.exit_code == 0, result.output
    assert "Master password changed." in result.output
    assert MASTER not in result.output and new_master not in result.output
    assert password_vault.unlock_vault(new_master)["entries"][0]["name"] == "GitHub"
    with pytest.raises(password_vault.VaultError):
        password_vault.unlock_vault(MASTER)

    result = runner.invoke(
        cli.main,
        ["vault", "get", "GitHub", "--show"],
        input="new master\n",
    )
    assert result.exit_code != 0
    assert password_vault.WRONG_PASSWORD_MESSAGE in result.output


def test_cli_generate_needs_no_password_prompt_for_entry(monkeypatch) -> None:
    _seed()
    monkeypatch.setattr(password_vault, "generate_password", lambda length=20: "NEW-gen-pass")
    result = CliRunner().invoke(
        cli.main, ["vault", "add", "NewSite", "--generate"], input=f"{MASTER}\n"
    )
    assert result.exit_code == 0, result.output
    entry = password_vault.get_entry(password_vault.unlock_vault(MASTER), "NewSite")
    assert entry["password"] == "NEW-gen-pass"
    assert "NEW-gen-pass" not in result.output


def test_cli_add_manual_password_requires_confirmation_match() -> None:
    _seed()
    result = CliRunner().invoke(
        cli.main,
        ["vault", "add", "Mismatch"],
        input=f"{MASTER}\nfirst-pass\nsecond-pass\n",
    )
    assert result.exit_code != 0
    assert "first-pass" not in result.output and "second-pass" not in result.output
    assert password_vault.get_entry(password_vault.unlock_vault(MASTER), "Mismatch") is None


def test_hello_flag_roundtrip_and_validation() -> None:
    vault = _seed()
    assert password_vault.hello_required(vault) is False
    password_vault.set_hello_required(vault, True)
    password_vault.save_vault(vault, MASTER)

    unlocked = password_vault.unlock_vault(MASTER)
    assert unlocked["hello_required"] is True
    assert password_vault.hello_required(unlocked) is True
    password_vault.add_entry(unlocked, "Mail", "mail-secret")
    password_vault.save_vault(unlocked, MASTER)
    unlocked = password_vault.unlock_vault(MASTER)
    assert password_vault.hello_required(unlocked) is True
    assert password_vault.get_entry(unlocked, "Mail")["password"] == "mail-secret"

    password_vault.set_hello_required(unlocked, False)
    password_vault.save_vault(unlocked, MASTER)
    final = password_vault.unlock_vault(MASTER)
    assert "hello_required" not in final
    assert password_vault.hello_required(final) is False

    assert password_vault._normalize_vault(
        {"entries": [], "hello_required": "yes"}
    ) == {"entries": []}
    for bad in ({}, {"entries": "nope"}):
        with pytest.raises(password_vault.VaultError, match="Invalid vault"):
            password_vault.hello_required(bad)
        with pytest.raises(password_vault.VaultError, match="Invalid vault"):
            password_vault.set_hello_required(bad, True)


def _enable_hello_in_store() -> None:
    vault = password_vault.unlock_vault(MASTER)
    password_vault.set_hello_required(vault, True)
    password_vault.save_vault(vault, MASTER)


def test_cli_hello_enable_status_and_gated_get(monkeypatch) -> None:
    _seed()
    runner = CliRunner()
    verifies = []
    monkeypatch.setattr(
        biometrics,
        "face_status",
        lambda force=False: {
            "available": True,
            "code": "available",
            "error": None,
        },
    )
    monkeypatch.setattr(
        biometrics,
        "face_verify",
        lambda timeout=60: verifies.append(True)
        or {"ok": True, "code": "verified", "error": None},
    )

    result = runner.invoke(cli.main, ["vault", "hello", "enable"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Windows Hello required for vault password reveal." in result.output
    assert MASTER not in result.output
    assert verifies == [True]
    assert password_vault.hello_required(password_vault.unlock_vault(MASTER)) is True

    result = runner.invoke(cli.main, ["vault", "hello", "status"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Windows Hello required: yes" in result.output

    result = runner.invoke(
        cli.main, ["vault", "get", "GitHub", "--show"], input=f"{MASTER}\n"
    )
    assert result.exit_code == 0, result.output
    assert "Password: gh-secret-123!" in result.output
    assert verifies == [True, True]


def test_cli_hello_denied_blocks_show_and_copy(monkeypatch) -> None:
    _seed()
    _enable_hello_in_store()
    monkeypatch.setattr(
        biometrics,
        "face_verify",
        lambda timeout=60: {
            "ok": False,
            "code": "not_verified",
            "error": "Face not recognized, or Windows Hello was cancelled.",
        },
    )
    prompts = []
    monkeypatch.setattr(
        clipboard,
        "_ask_permission",
        lambda action, item: prompts.append((action, item)) or True,
    )
    runner = CliRunner()
    for args in (
        ["vault", "get", "GitHub", "--show"],
        ["vault", "get", "GitHub"],
    ):
        result = runner.invoke(cli.main, args, input=f"{MASTER}\n")
        assert result.exit_code != 0, result.output
        assert "Windows Hello verification failed" in result.output
        assert "gh-secret-123!" not in result.output
    assert prompts == []


def test_cli_hello_enable_unavailable_or_denied_leaves_flag_off(monkeypatch) -> None:
    _seed()
    runner = CliRunner()
    verify_calls = []
    monkeypatch.setattr(
        biometrics,
        "face_verify",
        lambda timeout=60: verify_calls.append(True)
        or {
            "ok": False,
            "code": "not_verified",
            "error": "Face not recognized, or Windows Hello was cancelled.",
        },
    )
    monkeypatch.setattr(
        biometrics,
        "face_status",
        lambda force=False: {
            "available": False,
            "code": "unavailable",
            "error": "Windows Hello face is not set up for this account.",
        },
    )
    result = runner.invoke(cli.main, ["vault", "hello", "enable"], input=f"{MASTER}\n")
    assert result.exit_code != 0 and "Windows Hello face is not set up" in result.output
    assert verify_calls == []
    assert password_vault.hello_required(password_vault.unlock_vault(MASTER)) is False

    monkeypatch.setattr(
        biometrics,
        "face_status",
        lambda force=False: {
            "available": True,
            "code": "available",
            "error": None,
        },
    )
    result = runner.invoke(cli.main, ["vault", "hello", "enable"], input=f"{MASTER}\n")
    assert result.exit_code != 0 and "Windows Hello verification failed" in result.output
    assert verify_calls == [True]
    assert password_vault.hello_required(password_vault.unlock_vault(MASTER)) is False
    assert MASTER not in result.output


def test_cli_hello_disable_clears_gate_without_hello_prompt(monkeypatch) -> None:
    _seed()
    _enable_hello_in_store()
    verify_calls = []
    monkeypatch.setattr(
        biometrics,
        "face_verify",
        lambda timeout=60: verify_calls.append(True)
        or {"ok": True, "code": "verified", "error": None},
    )
    runner = CliRunner()

    result = runner.invoke(cli.main, ["vault", "hello", "disable"], input=f"{MASTER}\n")
    assert result.exit_code == 0, result.output
    assert "Windows Hello no longer required for vault password reveal." in result.output
    assert MASTER not in result.output
    assert verify_calls == []
    assert password_vault.hello_required(password_vault.unlock_vault(MASTER)) is False

    result = runner.invoke(
        cli.main, ["vault", "get", "GitHub", "--show"], input=f"{MASTER}\n"
    )
    assert result.exit_code == 0 and "Password: gh-secret-123!" in result.output
    assert verify_calls == []

    result = runner.invoke(cli.main, ["vault", "hello", "status"], input=f"{MASTER}\n")
    assert result.exit_code == 0 and "Windows Hello required: no" in result.output


def test_cli_hello_wrong_password_generic(monkeypatch) -> None:
    _seed()
    verify_calls = []
    monkeypatch.setattr(
        biometrics,
        "face_verify",
        lambda timeout=60: verify_calls.append(True)
        or {"ok": True, "code": "verified", "error": None},
    )
    for sub in ("status", "enable", "disable"):
        result = CliRunner().invoke(
            cli.main, ["vault", "hello", sub], input="bad-pass-xyz\n"
        )
        assert result.exit_code != 0
        assert password_vault.WRONG_PASSWORD_MESSAGE in result.output
        assert "bad-pass-xyz" not in result.output
    assert verify_calls == []


def test_unlock_corrupt_and_missing_store_errors(vault_env) -> None:
    vault_env.parent.mkdir(parents=True, exist_ok=True)
    vault_env.write_text("{broken", encoding="utf-8")
    with pytest.raises(password_vault.VaultError) as exc:
        password_vault.unlock_vault(MASTER)
    assert str(exc.value) == password_vault.WRONG_PASSWORD_MESSAGE
    vault_env.unlink()
    with pytest.raises(password_vault.VaultError, match="Vault not found"):
        password_vault.unlock_vault(MASTER)
