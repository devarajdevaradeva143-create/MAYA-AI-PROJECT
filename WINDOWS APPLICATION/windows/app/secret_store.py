"""Encrypt confidential settings values before they are written to disk.

`cloud.system_prompt` is stored encrypted in `settings.yaml` so the plain
instruction text does not sit in the file or in later backups.

Backends:
- Windows: DPAPI (`win32crypt.CryptProtectData`), tied to the current Windows
  user account. No key file to manage; a copied settings file is unreadable on
  another machine or user.
- Other platforms (tests/CI): Fernet with a local key file in the data root.

Errors never include the plaintext or the ciphertext.
"""

from __future__ import annotations

import base64
import os
import stat
from pathlib import Path

from app import paths

DPAPI_PREFIX = "dpapi:v1:"
FERNET_PREFIX = "fernet:v1:"


class SecretError(RuntimeError):
    """A secret could not be encrypted or decrypted."""


def is_encrypted(value: object) -> bool:
    """True when the value is an encrypted token made by this module."""
    return isinstance(value, str) and value.startswith((DPAPI_PREFIX, FERNET_PREFIX))


def encrypt(text: str) -> str:
    """Encrypt plaintext into a tagged token that is safe to store in YAML."""
    raw = text.encode("utf-8")
    win32crypt = _dpapi_module()
    if win32crypt is not None:
        try:
            blob = _dpapi_protect(win32crypt, raw)
        except Exception as exc:  # noqa: BLE001 - keep the failure text generic
            raise SecretError("Could not encrypt the value") from exc
        return DPAPI_PREFIX + base64.b64encode(blob).decode("ascii")
    try:
        token = _fernet().encrypt(raw)
    except Exception as exc:  # noqa: BLE001 - keep the failure text generic
        raise SecretError("Could not encrypt the value") from exc
    return FERNET_PREFIX + token.decode("ascii")


def decrypt(token: str) -> str:
    """Decrypt a token from `encrypt`. Raises `SecretError` on bad input."""
    if token.startswith(DPAPI_PREFIX):
        win32crypt = _dpapi_module()
        if win32crypt is None:
            raise SecretError("This value needs Windows to decrypt")
        try:
            blob = base64.b64decode(token[len(DPAPI_PREFIX) :], validate=True)
            raw = _dpapi_unprotect(win32crypt, blob)
        except Exception as exc:  # noqa: BLE001 - keep the failure text generic
            raise SecretError("Could not decrypt the stored value") from exc
        return _decode(raw)
    if token.startswith(FERNET_PREFIX):
        try:
            raw = _fernet().decrypt(token[len(FERNET_PREFIX) :].encode("ascii"))
        except Exception as exc:  # noqa: BLE001 - keep the failure text generic
            raise SecretError("Could not decrypt the stored value") from exc
        return _decode(raw)
    raise SecretError("Value is not encrypted")


# -- DPAPI ----------------------------------------------------------------


def _dpapi_module():
    """Return the pywin32 crypto module on Windows, else None."""
    if os.name != "nt":
        return None
    try:
        import win32crypt

        return win32crypt
    except Exception:  # noqa: BLE001 - fall back to Fernet
        return None


def _dpapi_flags(win32crypt) -> int:
    return int(getattr(win32crypt, "CRYPTPROTECT_UI_FORBIDDEN", 1))


def _dpapi_protect(win32crypt, raw: bytes) -> bytes:
    return win32crypt.CryptProtectData(
        raw, "Maya AI settings", None, None, None, _dpapi_flags(win32crypt)
    )


def _dpapi_unprotect(win32crypt, blob: bytes) -> bytes:
    return win32crypt.CryptUnprotectData(
        blob, None, None, None, _dpapi_flags(win32crypt)
    )[1]


# -- Fernet fallback ------------------------------------------------------


def _fernet_key_path() -> Path:
    return paths.data_root() / "secret.key"


def _fernet():
    from cryptography.fernet import Fernet

    key_path = _fernet_key_path()
    try:
        key = key_path.read_bytes().strip()
    except OSError:
        key = b""
    if not key:
        key = Fernet.generate_key()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        key_path.write_bytes(key)
        try:
            os.chmod(key_path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
    return Fernet(key)


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SecretError("Could not decrypt the stored value") from exc
