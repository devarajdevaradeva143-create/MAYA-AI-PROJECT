"""Memory management: view, edit, delete and export Maya's offline chat memory.

The chat history lives in ``MAYA AI/memory/offline/chat_history.json``
(``ChatHistory``). This module adds the user-facing controls promised by the
privacy model: see what Maya remembers, edit it, delete single entries or
everything matching a keyword ("forget that"), and export/import an
encrypted copy.

Exports are AES-256-GCM encrypted with a password (PBKDF2-HMAC-SHA256 key
derivation) and written only to the path the user gives - never to the cloud.
"""

from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .chat_history import ChatHistory

EXPORT_FORMAT = "maya-memory-export"
KDF_ITERATIONS = 480_000


# ── listing / editing ──────────────────────────────────────────────────────

def _entry(index: int, message: Dict[str, Any]) -> Dict[str, Any]:
    content = str(message.get("content", ""))
    return {
        "index": index,
        "role": str(message.get("role", "")),
        "content": content,
        "preview": content[:120].replace("\n", " "),
    }


def list_memory(limit: int = 20) -> List[Dict[str, Any]]:
    """Recent chat messages (oldest first) with their real indexes."""
    messages = ChatHistory().get_messages()
    start = max(0, len(messages) - max(1, int(limit)))
    return [_entry(index, messages[index]) for index in range(start, len(messages))]


def get_memory(index: int) -> Optional[Dict[str, Any]]:
    """One message by index, or None."""
    messages = ChatHistory().get_messages()
    if 0 <= index < len(messages):
        return _entry(index, messages[index])
    return None


def search_memory(keyword: str) -> List[Dict[str, Any]]:
    """Messages whose content contains ``keyword`` (case-insensitive)."""
    needle = (keyword or "").strip().lower()
    if not needle:
        return []
    messages = ChatHistory().get_messages()
    return [
        _entry(index, message)
        for index, message in enumerate(messages)
        if needle in str(message.get("content", "")).lower()
    ]


def edit_memory(index: int, content: str) -> bool:
    """Replace one message's content; False when the index is invalid."""
    history = ChatHistory()
    messages = history.get_messages()
    if not (0 <= index < len(messages)):
        return False
    messages[index] = {**messages[index], "content": content}
    history.messages = messages
    history.save()
    return True


def delete_memory(index: int) -> bool:
    """Delete one message; False when the index is invalid."""
    history = ChatHistory()
    messages = history.get_messages()
    if not (0 <= index < len(messages)):
        return False
    del messages[index]
    history.messages = messages
    history.save()
    return True


def forget(keyword: str) -> int:
    """Delete every non-system message containing ``keyword``; returns count.

    The system prompt is always kept, so the persona survives.
    """
    needle = (keyword or "").strip().lower()
    if not needle:
        return 0
    history = ChatHistory()
    kept = [
        message
        for message in history.messages
        if message.get("role") == "system"
        or needle not in str(message.get("content", "")).lower()
    ]
    removed = len(history.messages) - len(kept)
    if removed:
        history.messages = kept
        history.save()
    return removed


def clear_memory() -> int:
    """Delete every non-system message; returns count removed."""
    history = ChatHistory()
    kept = [message for message in history.messages if message.get("role") == "system"]
    removed = len(history.messages) - len(kept)
    history.messages = kept
    history.save()
    return removed


# ── encrypted export / import ─────────────────────────────────────────────

def _aesgcm():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:  # pragma: no cover - dependency is in the venv
        raise RuntimeError("cryptography is required for encrypted exports") from exc
    return AESGCM


def _derive_key(password: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    return PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=KDF_ITERATIONS,
    ).derive(password.encode("utf-8"))


def export_memory(out_path: str, password: str) -> Dict[str, Any]:
    """Write an encrypted memory export; returns path + message count."""
    history = ChatHistory()
    payload = json.dumps(
        {
            "persona": history.persona,
            "messages": history.messages,
            "exported": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
        ensure_ascii=False,
    ).encode("utf-8")

    salt = os.urandom(16)
    nonce = os.urandom(12)
    ciphertext = _aesgcm()(_derive_key(password, salt)).encrypt(nonce, payload, None)
    envelope = {
        "format": EXPORT_FORMAT,
        "version": 1,
        "kdf": {
            "algorithm": "PBKDF2-HMAC-SHA256",
            "iterations": KDF_ITERATIONS,
            "salt": base64.b64encode(salt).decode("ascii"),
        },
        "cipher": {
            "algorithm": "AES-256-GCM",
            "nonce": base64.b64encode(nonce).decode("ascii"),
        },
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }
    path = Path(out_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return {"path": str(path), "messages": len(history.messages)}


def import_memory(in_path: str, password: str, replace: bool = False) -> Dict[str, Any]:
    """Decrypt an export back into the chat history."""
    envelope = json.loads(Path(in_path).expanduser().read_text(encoding="utf-8"))
    if envelope.get("format") != EXPORT_FORMAT:
        raise ValueError("not a Maya memory export")
    salt = base64.b64decode(envelope["kdf"]["salt"])
    nonce = base64.b64decode(envelope["cipher"]["nonce"])
    ciphertext = base64.b64decode(envelope["ciphertext"])
    plaintext = _aesgcm()(_derive_key(password, salt)).decrypt(nonce, ciphertext, None)
    data = json.loads(plaintext.decode("utf-8"))

    history = ChatHistory()
    imported = [m for m in data.get("messages", []) if isinstance(m, dict)]
    if replace:
        history.messages = imported
    else:
        history.messages.extend(imported)
    history.save()
    return {"messages": len(imported)}


__all__ = [
    "list_memory",
    "get_memory",
    "search_memory",
    "edit_memory",
    "delete_memory",
    "forget",
    "clear_memory",
    "export_memory",
    "import_memory",
]
