"""Local encrypted password vault (offline, master-password protected).

Only an encrypted envelope is written to disk
(``MAYA AI/memory/offline/vault.json``; override with ``MAYA_VAULT_STORE``):
PBKDF2-HMAC-SHA256 derives a key from the master password and a random salt,
then AES-256-GCM encrypts the JSON vault with a random nonce. Entry names,
usernames and passwords never appear in plaintext on disk.

The master password is never stored. Wrong passwords and tampered envelopes
produce the same generic error. Callers are responsible for not logging or
printing secrets; the CLI only shows an entry password after explicit
``--show``.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

from .local_store import resolve_store, save_json

ENV_VAULT_STORE = "MAYA_VAULT_STORE"
STORE_FILENAME = "vault.json"
FORMAT = "maya-vault"
VERSION = 1
KDF_ALGORITHM = "PBKDF2-HMAC-SHA256"
CIPHER_ALGORITHM = "AES-256-GCM"
KDF_ITERATIONS = 480_000
MIN_KDF_ITERATIONS = 1_000
MAX_KDF_ITERATIONS = 10_000_000
SALT_BYTES = 16
NONCE_BYTES = 12
GENERATED_LENGTH = 20
WRONG_PASSWORD_MESSAGE = "Wrong master password or corrupt vault"

_LOWER = "abcdefghijkmnopqrstuvwxyz"
_UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"
_DIGITS = "23456789"
_SYMBOLS = "!@#$%^&*-_=+"
_ALL_CHARS = _LOWER + _UPPER + _DIGITS + _SYMBOLS


class VaultError(ValueError):
    """User-facing vault error (never includes secret values)."""


def store_path() -> Path:
    """Active vault file (env override wins)."""
    return resolve_store(ENV_VAULT_STORE, STORE_FILENAME)


def vault_exists() -> bool:
    """True when a vault file exists at the active path."""
    return store_path().is_file()


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _require_password(password: str, label: str = "master password") -> str:
    if not isinstance(password, str) or not password:
        raise VaultError(f"{label} is required")
    return password


def _restrict_permissions(path: Path) -> None:
    """Best-effort owner-only permission on the vault file."""
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _aesgcm():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:  # pragma: no cover - dependency is in the venv
        raise VaultError("cryptography is required for the password vault") from exc
    return AESGCM


def _derive_key(password: str, salt: bytes, iterations: int) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    derived = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=iterations,
    ).derive(password.encode("utf-8"))
    return derived


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(value: Any) -> bytes:
    if not isinstance(value, str) or not value:
        raise ValueError("missing base64 field")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("invalid base64 field") from exc


def _encrypt_payload(vault: dict[str, Any], master_password: str) -> dict[str, Any]:
    payload = json.dumps(vault, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    salt = os.urandom(SALT_BYTES)
    nonce = os.urandom(NONCE_BYTES)
    key = _derive_key(master_password, salt, KDF_ITERATIONS)
    ciphertext = _aesgcm()(key).encrypt(nonce, payload, None)
    return {
        "format": FORMAT,
        "version": VERSION,
        "kdf": {
            "algorithm": KDF_ALGORITHM,
            "iterations": KDF_ITERATIONS,
            "salt": _b64(salt),
        },
        "cipher": {
            "algorithm": CIPHER_ALGORITHM,
            "nonce": _b64(nonce),
        },
        "ciphertext": _b64(ciphertext),
    }


def _normalize_vault(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ValueError("invalid vault payload")
    entries: list[dict[str, str]] = []
    for raw in data["entries"]:
        if not isinstance(raw, dict):
            raise ValueError("invalid vault entry")
        name = raw.get("name")
        password = raw.get("password")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("invalid vault entry name")
        if not isinstance(password, str) or not password:
            raise ValueError("invalid vault entry password")
        entries.append(
            {
                "name": name.strip(),
                "username": str(raw.get("username") or "").strip(),
                "password": password,
                "note": str(raw.get("note") or "").strip(),
                "created_at": str(raw.get("created_at") or ""),
                "updated_at": str(raw.get("updated_at") or ""),
            }
        )
    result: dict[str, Any] = {"entries": entries}
    if data.get("hello_required") is True:
        result["hello_required"] = True
    return result


def _decrypt_envelope(envelope: Any, master_password: str) -> dict[str, Any]:
    if not isinstance(envelope, dict):
        raise ValueError("invalid envelope")
    if envelope.get("format") != FORMAT or envelope.get("version") != VERSION:
        raise ValueError("unsupported envelope")
    kdf = envelope.get("kdf")
    cipher = envelope.get("cipher")
    if not isinstance(kdf, dict) or not isinstance(cipher, dict):
        raise ValueError("invalid envelope")
    if kdf.get("algorithm") != KDF_ALGORITHM or cipher.get("algorithm") != CIPHER_ALGORITHM:
        raise ValueError("unsupported algorithms")
    iterations = kdf.get("iterations")
    if (
        isinstance(iterations, bool)
        or not isinstance(iterations, int)
        or not MIN_KDF_ITERATIONS <= iterations <= MAX_KDF_ITERATIONS
    ):
        raise ValueError("invalid iterations")
    salt = _unb64(kdf.get("salt"))
    nonce = _unb64(cipher.get("nonce"))
    ciphertext = _unb64(envelope.get("ciphertext"))
    if len(salt) < SALT_BYTES or len(nonce) != NONCE_BYTES:
        raise ValueError("invalid crypto parameters")
    key = _derive_key(master_password, salt, iterations)
    plaintext = _aesgcm()(key).decrypt(nonce, ciphertext, None)
    return _normalize_vault(json.loads(plaintext.decode("utf-8")))


def unlock_vault(master_password: str) -> dict[str, Any]:
    """Decrypt and return the in-memory vault, or raise a generic error.

    Wrong password, tampered data and corrupt envelopes all give the same
    message: ``Wrong master password or corrupt vault``.
    """
    path = store_path()
    if not path.is_file():
        raise VaultError("Vault not found. Run 'maya vault init' first.")
    try:
        raw = path.read_text(encoding="utf-8")
        envelope = json.loads(raw)
    except OSError as exc:
        raise VaultError("Could not read vault file.") from exc
    except (ValueError, UnicodeError) as exc:
        raise VaultError(WRONG_PASSWORD_MESSAGE) from exc
    if not isinstance(master_password, str) or not master_password:
        raise VaultError(WRONG_PASSWORD_MESSAGE)
    try:
        return _decrypt_envelope(envelope, master_password)
    except Exception as exc:
        raise VaultError(WRONG_PASSWORD_MESSAGE) from exc


def save_vault(vault: dict[str, Any], master_password: str) -> None:
    """Encrypt ``vault`` with a fresh salt/nonce and write atomically."""
    password = _require_password(master_password)
    normalized = _normalize_vault(vault) if isinstance(vault, dict) else None
    if normalized is None:
        raise VaultError("Invalid vault data.")
    try:
        envelope = _encrypt_payload(normalized, password)
    except VaultError:
        raise
    except Exception as exc:
        raise VaultError("Could not encrypt vault.") from exc
    path = store_path()
    if not save_json(path, envelope):
        raise OSError("Could not write vault file.")
    _restrict_permissions(path)


def init_vault(master_password: str) -> dict[str, Any]:
    """Create a new empty encrypted vault; refuses to overwrite an existing one."""
    password = _require_password(master_password)
    if store_path().exists():
        raise VaultError("Vault already exists.")
    vault: dict[str, Any] = {"entries": []}
    save_vault(vault, password)
    return vault


def generate_password(length: int = GENERATED_LENGTH) -> str:
    """Generate a strong random password with all character classes."""
    try:
        size = int(length)
    except (TypeError, ValueError) as exc:
        raise ValueError("length must be a whole number") from exc
    if size < 8:
        raise ValueError("length must be at least 8")
    chars = [
        secrets.choice(_LOWER),
        secrets.choice(_UPPER),
        secrets.choice(_DIGITS),
        secrets.choice(_SYMBOLS),
    ]
    chars.extend(secrets.choice(_ALL_CHARS) for _ in range(size - len(chars)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _find_index(entries: list[dict[str, str]], name: str) -> int:
    key = str(name or "").strip().casefold()
    if not key:
        return -1
    for index, entry in enumerate(entries):
        if entry["name"].casefold() == key:
            return index
    return -1


def add_entry(
    vault: dict[str, Any],
    name: str,
    password: str,
    username: str = "",
    note: str = "",
) -> dict[str, str]:
    """Add a new entry to an in-memory vault (call ``save_vault`` after)."""
    entries = vault.get("entries") if isinstance(vault, dict) else None
    if not isinstance(entries, list):
        raise VaultError("Invalid vault data.")
    clean_name = " ".join(str(name or "").split())
    if not clean_name:
        raise VaultError("entry name is required")
    if len(clean_name) > 100:
        raise VaultError("entry name is too long (max 100 characters)")
    if not isinstance(password, str) or not password:
        raise VaultError("entry password is required")
    clean_username = " ".join(str(username or "").split())
    if len(clean_username) > 200:
        raise VaultError("username is too long (max 200 characters)")
    clean_note = " ".join(str(note or "").split())
    if len(clean_note) > 500:
        raise VaultError("note is too long (max 500 characters)")
    if _find_index(entries, clean_name) != -1:
        raise VaultError(f"entry already exists: {clean_name}")
    timestamp = _now()
    entry = {
        "name": clean_name,
        "username": clean_username,
        "password": password,
        "note": clean_note,
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    entries.append(entry)
    return dict(entry)


def list_entries(vault: dict[str, Any]) -> list[dict[str, Any]]:
    """Entry summaries (never includes passwords), sorted by name."""
    entries = vault.get("entries") if isinstance(vault, dict) else None
    if not isinstance(entries, list):
        raise VaultError("Invalid vault data.")
    summaries = [
        {
            "name": entry.get("name", ""),
            "username": entry.get("username", ""),
            "note": entry.get("note", ""),
            "created_at": entry.get("created_at", ""),
            "updated_at": entry.get("updated_at", ""),
            "has_password": bool(entry.get("password")),
        }
        for entry in entries
        if isinstance(entry, dict)
    ]
    summaries.sort(key=lambda item: item["name"].casefold())
    return summaries


def get_entry(vault: dict[str, Any], name: str) -> dict[str, str] | None:
    """Return a copy of one entry (including password), or ``None``."""
    entries = vault.get("entries") if isinstance(vault, dict) else None
    if not isinstance(entries, list):
        raise VaultError("Invalid vault data.")
    index = _find_index(entries, name)
    if index == -1:
        return None
    return dict(entries[index])


def remove_entry(vault: dict[str, Any], name: str) -> dict[str, str]:
    """Remove one entry from the in-memory vault and return it."""
    entries = vault.get("entries") if isinstance(vault, dict) else None
    if not isinstance(entries, list):
        raise VaultError("Invalid vault data.")
    index = _find_index(entries, name)
    if index == -1:
        raise VaultError(f"entry not found: {name}")
    return entries.pop(index)


def hello_required(vault: dict[str, Any]) -> bool:
    """True when revealing/copying passwords must pass Windows Hello."""
    if not isinstance(vault, dict) or not isinstance(vault.get("entries"), list):
        raise VaultError("Invalid vault data.")
    return vault.get("hello_required") is True


def set_hello_required(vault: dict[str, Any], required: bool) -> None:
    """Set or clear the opt-in Windows Hello reveal gate (in-memory)."""
    if not isinstance(vault, dict) or not isinstance(vault.get("entries"), list):
        raise VaultError("Invalid vault data.")
    if required:
        vault["hello_required"] = True
    else:
        vault.pop("hello_required", None)


def change_master_password(old_password: str, new_password: str) -> None:
    """Re-encrypt the vault with a new master password after verifying the old."""
    new = _require_password(new_password, "new master password")
    vault = unlock_vault(old_password)
    save_vault(vault, new)


__all__ = [
    "ENV_VAULT_STORE",
    "FORMAT",
    "VERSION",
    "KDF_ALGORITHM",
    "CIPHER_ALGORITHM",
    "KDF_ITERATIONS",
    "GENERATED_LENGTH",
    "WRONG_PASSWORD_MESSAGE",
    "VaultError",
    "store_path",
    "vault_exists",
    "init_vault",
    "unlock_vault",
    "save_vault",
    "generate_password",
    "add_entry",
    "list_entries",
    "get_entry",
    "remove_entry",
    "hello_required",
    "set_hello_required",
    "change_master_password",
]
