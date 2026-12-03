"""Local-first internet P2P core for Maya AI.

No cloud service, no data retention, no autonomous action. This module owns:

    * a local ECDSA P-256 identity + pairing code (private key never leaves the device)
    * signed manual offer/answer signaling payloads (QR or copy/paste)
    * a framed data-channel protocol (control/chat/files/screen/tunnel)
    * an optional WebRTC session backed by ``aiortc``

``aiortc`` is imported lazily. When it is missing, WebRTC methods fail with
``P2PError('aiortc_missing')`` instead of breaking import or silently falling
back to a cloud relay.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import inspect
import json
import os
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterator

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from custom.config import PROJECT_ROOT, load_settings

VERSION = 3
IDENTITY_VERSION = 3
IDENTITY_ALG = "ec-p256"
INVITE_KIND = "maya-p2p-invite"
OFFER_KIND = "maya-p2p-offer"
ANSWER_KIND = "maya-p2p-answer"
CHANNELS = ("control", "chat", "files", "screen", "tunnel")
TUNNEL_CHANNEL = "tunnel"
MAX_FRAME_BYTES = 16 * 1024 * 1024
ICE_WAIT_SECONDS = 12.0
SIGNAL_TTL_SECONDS = 120

# Replay protection: one accepted offer/answer per session id until expiry.
_USED_SIGNALS: dict[str, int] = {}
_USED_LOCK = threading.RLock()


class P2PError(Exception):
    """P2P failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str | None = None) -> None:
        self.code = code
        self.message = message or code
        super().__init__(self.message)


# -- base64url JSON payloads -------------------------------------------------

def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes:
    if not isinstance(text, str) or not text:
        raise P2PError("bad_payload", "Payload is empty")
    padding = "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode(text + padding)
    except (binascii.Error, ValueError) as exc:
        raise P2PError("bad_payload", "Payload is not valid base64url") from exc


def encode_payload(obj: dict[str, Any]) -> str:
    """Encode a signaling object as compact base64url JSON."""
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return _b64u_encode(raw)


def decode_payload(text: str) -> dict[str, Any]:
    """Decode a signaling object. Never raises for malformed input."""
    try:
        obj = json.loads(_b64u_decode(text).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise P2PError("bad_payload", "Payload is not valid JSON") from exc
    if not isinstance(obj, dict):
        raise P2PError("bad_payload", "Payload must be a JSON object")
    return obj


def fingerprint(public_key_b64: str) -> str:
    """Stable 32-hex-char fingerprint of a DER P-256 public key."""
    try:
        raw = base64.b64decode(public_key_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise P2PError("bad_identity", "Public key is invalid") from exc
    return hashlib.sha256(raw).hexdigest()[:32]


# -- local identity + invite -------------------------------------------------

@dataclass(frozen=True)
class Identity:
    device_id: str
    public_key_b64: str
    fingerprint: str
    private_key_b64: str = field(repr=False)
    alg: str = IDENTITY_ALG

    def to_dict(self) -> dict[str, Any]:
        return {
            "v": IDENTITY_VERSION,
            "alg": self.alg,
            "device_id": self.device_id,
            "public_key": self.public_key_b64,
            "fingerprint": self.fingerprint,
            "private_key": self.private_key_b64,
        }

    def sign(self, data: bytes) -> str:
        """Sign bytes with the local private key; returns base64 DER ECDSA."""
        private = serialization.load_der_private_key(
            base64.b64decode(self.private_key_b64, validate=True),
            password=None,
        )
        signature = private.sign(data, ec.ECDSA(hashes.SHA256()))
        return base64.b64encode(signature).decode("ascii")

    @staticmethod
    def verify(public_key_b64: str, signature_b64: str, data: bytes) -> bool:
        """Verify a base64 DER ECDSA signature. Never raises for bad input."""
        try:
            public = serialization.load_der_public_key(
                base64.b64decode(public_key_b64, validate=True)
            )
            public.verify(
                base64.b64decode(signature_b64, validate=True),
                data,
                ec.ECDSA(hashes.SHA256()),
            )
            return True
        except (InvalidSignature, ValueError, TypeError, binascii.Error):
            return False


@dataclass(frozen=True)
class Signal:
    """A verified v3 offer or answer."""

    kind: str
    sdp: str
    sid: str
    exp: int
    device_id: str
    device_name: str
    public_key_b64: str
    fingerprint: str
    offer_hash: str
    canonical: bytes = field(repr=False)


def _lp(value: bytes) -> bytes:
    return len(value).to_bytes(4, "big") + value


def _canonical_signal(
    *,
    kind: str,
    sdp: str,
    sid: str,
    exp: int,
    public_key_b64: str,
    device_id: str,
    device_name: str,
    offer_hash: str = "",
) -> bytes:
    """Canonical bytes covered by the ECDSA signature.

    Length-prefixed fields avoid separator ambiguity. The SDP is hashed so the
    signed transcript stays compact; the full SDP is still carried separately.
    """
    sdp_hash = hashlib.sha256(sdp.encode("utf-8")).hexdigest().encode("ascii")
    return b"maya-p2p-v3" + b"".join(
        _lp(part)
        for part in (
            kind.encode("utf-8"),
            sid.encode("utf-8"),
            str(int(exp)).encode("ascii"),
            sdp_hash,
            public_key_b64.encode("ascii"),
            device_id.encode("utf-8"),
            device_name.encode("utf-8"),
            offer_hash.encode("ascii"),
        )
    )


def build_signal(
    identity: Identity,
    kind: str,
    sdp: str,
    sid: str,
    exp: int,
    device_name: str = "",
    *,
    offer_hash: str = "",
) -> tuple[dict[str, Any], bytes]:
    """Build a signed offer/answer payload and return (dict, canonical bytes)."""
    if kind not in (OFFER_KIND, ANSWER_KIND):
        raise P2PError("bad_signal", "Unknown signal kind")
    canonical = _canonical_signal(
        kind=kind,
        sdp=sdp,
        sid=sid,
        exp=exp,
        public_key_b64=identity.public_key_b64,
        device_id=identity.device_id,
        device_name=device_name,
        offer_hash=offer_hash,
    )
    payload = {
        "v": VERSION,
        "kind": kind,
        "type": "offer" if kind == OFFER_KIND else "answer",
        "sdp": sdp,
        "sid": sid,
        "exp": int(exp),
        "did": identity.device_id,
        "name": device_name,
        "pub": identity.public_key_b64,
        "fp": identity.fingerprint,
        "sig": identity.sign(canonical),
        "offer_hash": offer_hash,
    }
    return payload, canonical


def encode_signal(payload: dict[str, Any]) -> str:
    return encode_payload(payload)


def _consume_signal(kind: str, sid: str, exp: int) -> None:
    now = int(time.time())
    key = f"{kind}:{sid}"
    with _USED_LOCK:
        for used, expiry in list(_USED_SIGNALS.items()):
            if expiry <= now:
                _USED_SIGNALS.pop(used, None)
        if key in _USED_SIGNALS:
            raise P2PError("replayed", "This signaling code was already used")
        _USED_SIGNALS[key] = int(exp)


def reset_replay_cache() -> None:
    """Test helper: clear the in-memory replay cache."""
    with _USED_LOCK:
        _USED_SIGNALS.clear()


def decode_signal(
    text: str,
    expected_kind: str,
    *,
    expected_peer_pub: str | None = None,
    expected_offer_hash: str | None = None,
    consume: bool = True,
) -> Signal:
    """Decode and verify a signed offer/answer. Raises ``P2PError``."""
    obj = decode_payload(text)
    if obj.get("v") != VERSION or obj.get("kind") != expected_kind:
        raise P2PError("bad_signal", "Not a Maya P2P signal")
    expected_type = "offer" if expected_kind == OFFER_KIND else "answer"
    if obj.get("type") != expected_type:
        raise P2PError("bad_signal", "Signal type is invalid")
    try:
        sdp = str(obj["sdp"])
        sid = str(obj["sid"])
        exp = int(obj["exp"])
        did = str(obj.get("did", ""))
        name = str(obj.get("name", ""))
        pub = str(obj["pub"])
        fp = str(obj["fp"])
        sig = str(obj["sig"])
        offer_hash = str(obj.get("offer_hash", ""))
    except (KeyError, TypeError, ValueError) as exc:
        raise P2PError("bad_signal", "Signal fields are invalid") from exc
    if not sdp or not sid or not pub or not sig:
        raise P2PError("bad_signal", "Signal fields are empty")
    if exp <= int(time.time()):
        raise P2PError("expired", "Signaling code expired")
    if len(fp) != 32:
        raise P2PError("bad_fingerprint", "Fingerprint is invalid")
    if fingerprint(pub) != fp:
        raise P2PError("bad_fingerprint", "Signal fingerprint mismatch")
    if expected_peer_pub and not hmac.compare_digest(pub, expected_peer_pub):
        raise P2PError("peer_mismatch", "Signal is from a different device")
    if expected_kind == ANSWER_KIND:
        if len(offer_hash) != 64:
            raise P2PError("bad_signal", "Answer is not bound to an offer")
        if expected_offer_hash and not hmac.compare_digest(offer_hash, expected_offer_hash):
            raise P2PError("offer_mismatch", "Answer does not match this offer")
    canonical = _canonical_signal(
        kind=expected_kind,
        sdp=sdp,
        sid=sid,
        exp=exp,
        public_key_b64=pub,
        device_id=did,
        device_name=name,
        offer_hash=offer_hash,
    )
    if not Identity.verify(pub, sig, canonical):
        raise P2PError("bad_signature", "Signal signature is invalid")
    if consume:
        _consume_signal(expected_kind, sid, exp)
    return Signal(
        kind=expected_kind,
        sdp=sdp,
        sid=sid,
        exp=exp,
        device_id=did,
        device_name=name,
        public_key_b64=pub,
        fingerprint=fp,
        offer_hash=offer_hash,
        canonical=canonical,
    )


def short_auth_string(public_key_a: str, public_key_b: str) -> str:
    """Six hex chars both devices can show; compare out of band."""
    try:
        a = base64.b64decode(public_key_a, validate=True)
        b = base64.b64decode(public_key_b, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise P2PError("bad_identity", "Public key is invalid") from exc
    first, second = sorted((a, b))
    digest = hashlib.sha256(b"maya-sas-v1" + first + second).hexdigest()[:6].upper()
    return f"{digest[:3]}-{digest[3:]}"


@dataclass(frozen=True)
class Invite:
    device_id: str
    public_key_b64: str
    fingerprint: str
    host: str
    port: int
    code: str
    session_id: str
    expires_at: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "v": VERSION,
            "kind": INVITE_KIND,
            "did": self.device_id,
            "pub": self.public_key_b64,
            "fp": self.fingerprint,
            "host": self.host,
            "port": self.port,
            "code": self.code,
            "sid": self.session_id,
            "exp": self.expires_at,
        }

    def to_text(self) -> str:
        return encode_payload(self.to_dict())


def encode_invite(invite: Invite) -> str:
    return invite.to_text()


def decode_invite(text: str) -> Invite:
    obj = decode_payload(text)
    if obj.get("v") != VERSION or obj.get("kind") != INVITE_KIND:
        raise P2PError("bad_invite", "Not a Maya P2P invite")
    try:
        pub = str(obj["pub"])
        fp = str(obj["fp"])
        port = int(obj.get("port", 0))
        expires = int(obj["exp"])
        code = str(obj["code"])
    except (KeyError, TypeError, ValueError) as exc:
        raise P2PError("bad_invite", "Invite fields are invalid") from exc
    if fingerprint(pub) != fp:
        raise P2PError("bad_fingerprint", "Invite fingerprint mismatch")
    if expires <= int(time.time()):
        raise P2PError("expired", "Invite expired")
    if not code.isdigit() or len(code) != 6:
        raise P2PError("bad_code", "Invite code must be 6 digits")
    if port < 0 or port > 65535:
        raise P2PError("bad_invite", "Invite port is invalid")
    return Invite(
        device_id=str(obj.get("did", "")),
        public_key_b64=pub,
        fingerprint=fp,
        host=str(obj.get("host", "")),
        port=port,
        code=code,
        session_id=str(obj.get("sid", "")),
        expires_at=expires,
    )


def _identity_path() -> Path:
    memory = load_settings().get("memory", {})
    base = memory.get("offline", "memory/offline") if isinstance(memory, dict) else "memory/offline"
    root = Path(base)
    if not root.is_absolute():
        root = PROJECT_ROOT / "MAYA AI" / root
    return root / "devices" / "p2p_identity.json"


class PeerPinStore:
    """Persists the one peer public key that was accepted during pairing.

    The key is stored next to the local identity with owner-only permissions
    (best effort on Windows). A corrupt or self-inconsistent file is ignored so
    a damaged file cannot silently pin an attacker's key.
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = (
            Path(path) if path is not None else _identity_path().with_name("p2p_peer.json")
        )

    def load(self) -> dict[str, str]:
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        public_key = str(data.get("public_key") or "")
        peer_fingerprint = str(data.get("fingerprint") or "")
        if not public_key or len(peer_fingerprint) != 32:
            return {}
        try:
            if fingerprint(public_key) != peer_fingerprint:
                return {}
        except P2PError:
            return {}
        return {
            "device_id": str(data.get("device_id") or ""),
            "public_key": public_key,
            "fingerprint": peer_fingerprint,
        }

    def save(self, device_id: str, public_key: str, peer_fingerprint: str) -> None:
        if not public_key or fingerprint(public_key) != peer_fingerprint:
            raise P2PError("bad_fingerprint", "Peer pin fingerprint mismatch")
        payload = {
            "v": 1,
            "device_id": str(device_id or ""),
            "public_key": public_key,
            "fingerprint": peer_fingerprint,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            self.path.unlink(missing_ok=True)
            temp.replace(self.path)
        except OSError:
            temp.unlink(missing_ok=True)
            raise
        try:  # best effort on Windows; not all filesystems support chmod
            self.path.chmod(0o600)
        except OSError:
            pass

    def clear(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass


class IdentityStore:
    """Creates and loads the device's local P2P identity."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else _identity_path()

    def _generate(self) -> Identity:
        private = ec.generate_private_key(ec.SECP256R1())
        priv_der = private.private_bytes(
            serialization.Encoding.DER,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        pub_der = private.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        pub_b64 = base64.b64encode(pub_der).decode("ascii")
        fp = fingerprint(pub_b64)
        return Identity(
            device_id=f"maya-{fp[:12]}",
            public_key_b64=pub_b64,
            fingerprint=fp,
            private_key_b64=base64.b64encode(priv_der).decode("ascii"),
        )

    def _backup_old(self) -> None:
        """Keep the old identity file aside before a v3 migration."""
        if not self.path.is_file():
            return
        backup = self.path.with_suffix(f".v2-{int(time.time())}.bak")
        try:
            self.path.replace(backup)
        except OSError:
            pass

    @staticmethod
    def _valid_identity(pub: str, priv: str, fp: str) -> bool:
        try:
            private = serialization.load_der_private_key(
                base64.b64decode(priv, validate=True), password=None
            )
            derived = private.public_key().public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            if base64.b64encode(derived).decode("ascii") != pub:
                return False
            if fingerprint(pub) != fp:
                return False
            probe = b"maya-p2p-identity-probe"
            signature = base64.b64encode(
                private.sign(probe, ec.ECDSA(hashes.SHA256()))
            ).decode("ascii")
            return Identity.verify(pub, signature, probe)
        except (ValueError, TypeError, binascii.Error):
            return False

    def load_or_create(self) -> Identity:
        if self.path.is_file():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = None
            if isinstance(data, dict) and data.get("alg") == IDENTITY_ALG:
                try:
                    pub = str(data["public_key"])
                    priv = str(data["private_key"])
                    fp = str(data["fingerprint"])
                except (KeyError, TypeError, ValueError):
                    pub = priv = fp = ""
                if pub and priv and fp and self._valid_identity(pub, priv, fp):
                    return Identity(
                        device_id=str(data.get("device_id") or f"maya-{fp[:12]}"),
                        public_key_b64=pub,
                        fingerprint=fp,
                        private_key_b64=priv,
                    )
            # Old Ed25519 or corrupt identity: keep a backup and rotate to v3.
            self._backup_old()

        identity = self._generate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(identity.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        try:  # best effort on Windows; not all filesystems support chmod
            self.path.chmod(0o600)
        except OSError:
            pass
        return identity

    def create_invite(
        self,
        host: str = "",
        port: int = 0,
        ttl_seconds: int = 120,
        identity: Identity | None = None,
    ) -> Invite:
        ident = identity or self.load_or_create()
        try:
            ttl = max(30, min(int(ttl_seconds), 600))
        except (TypeError, ValueError):
            ttl = 120
        try:
            safe_port = max(0, min(int(port), 65535))
        except (TypeError, ValueError):
            safe_port = 0
        return Invite(
            device_id=ident.device_id,
            public_key_b64=ident.public_key_b64,
            fingerprint=ident.fingerprint,
            host=str(host or ""),
            port=safe_port,
            code=f"{secrets.randbelow(1_000_000):06d}",
            session_id=_b64u_encode(secrets.token_bytes(12)),
            expires_at=int(time.time()) + ttl,
        )


# -- data-channel framing ----------------------------------------------------

def encode_frame(channel: str, payload: dict[str, Any]) -> bytes:
    """Frame a JSON payload with a 4-byte big-endian length prefix."""
    if channel not in CHANNELS:
        raise P2PError("bad_channel", f"Unknown channel: {channel}")
    body = json.dumps(
        {"channel": channel, "payload": payload},
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    if len(body) > MAX_FRAME_BYTES:
        raise P2PError("too_large", "Frame exceeds 16 MiB")
    return len(body).to_bytes(4, "big") + body


def decode_frame(buffer: bytes) -> tuple[dict[str, Any], bytes] | None:
    """Return ``(frame, remainder)``, or None while the frame is incomplete."""
    if len(buffer) < 4:
        return None
    size = int.from_bytes(buffer[:4], "big")
    if size <= 0 or size > MAX_FRAME_BYTES:
        raise P2PError("bad_frame", "Frame length is invalid")
    if len(buffer) < 4 + size:
        return None
    body = buffer[4 : 4 + size]
    try:
        obj = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise P2PError("bad_frame", "Frame is not valid UTF-8 JSON") from exc
    if not isinstance(obj, dict) or obj.get("channel") not in CHANNELS or "payload" not in obj:
        raise P2PError("bad_frame", "Frame header is invalid")
    if not isinstance(obj["payload"], dict):
        raise P2PError("bad_frame", "Frame payload must be an object")
    return obj, buffer[4 + size :]


def _as_frame(item: Any) -> dict[str, Any]:
    if isinstance(item, (bytes, bytearray)):
        result = decode_frame(bytes(item))
        if result is None:
            raise P2PError("bad_frame", "Incomplete file frame")
        frame, remainder = result
        if remainder:
            raise P2PError("bad_frame", "File frame has trailing bytes")
        return frame
    if isinstance(item, dict) and item.get("channel") == "files" and isinstance(item.get("payload"), dict):
        return item
    raise P2PError("bad_frame", "Not a file frame")


def chunk_file(path: str | Path, chunk_id: str, chunk_size: int = 16 * 1024) -> Iterator[bytes]:
    """Yield framed, SHA-256-verifiable chunks of a local file."""
    data = Path(path).read_bytes()
    try:
        size = max(1024, min(int(chunk_size), 1024 * 1024))
    except (TypeError, ValueError):
        size = 16 * 1024
    total = max(1, (len(data) + size - 1) // size)
    digest = hashlib.sha256(data).hexdigest()
    name = Path(path).name
    for index in range(total):
        part = data[index * size : (index + 1) * size]
        yield encode_frame(
            "files",
            {
                "type": "chunk",
                "chunk_id": chunk_id,
                "name": name,
                "index": index,
                "total": total,
                "data_b64": base64.b64encode(part).decode("ascii"),
                "sha256": digest,
            },
        )


def reassemble_chunks(frames: Any) -> bytes:
    """Reassemble and verify chunks. Accepts encoded bytes or frame dicts."""
    parts: dict[int, bytes] = {}
    digest = ""
    chunk_id = ""
    total = 0
    for item in frames:
        frame = _as_frame(item)
        payload = frame["payload"]
        if payload.get("type") != "chunk":
            raise P2PError("bad_chunk", "Unexpected file frame type")
        cid = str(payload.get("chunk_id", ""))
        if chunk_id and cid != chunk_id:
            raise P2PError("bad_chunk", "Mixed chunk ids")
        chunk_id = cid
        try:
            index = int(payload["index"])
            expected_total = int(payload["total"])
        except (KeyError, TypeError, ValueError) as exc:
            raise P2PError("bad_chunk", "Chunk index/total invalid") from exc
        if total and expected_total != total:
            raise P2PError("bad_chunk", "Chunk total mismatch")
        total = expected_total
        sha = str(payload.get("sha256", ""))
        if digest and sha != digest:
            raise P2PError("bad_chunk", "Chunk hash mismatch")
        digest = sha
        try:
            parts[index] = base64.b64decode(str(payload.get("data_b64", "")), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise P2PError("bad_chunk", "Chunk data invalid") from exc
    if not total or len(parts) != total:
        raise P2PError("bad_chunk", "Missing chunks")
    try:
        missing = sorted(set(range(total)) - set(parts))
    except TypeError as exc:
        raise P2PError("bad_chunk", "Chunk indices invalid") from exc
    if missing:
        raise P2PError("bad_chunk", f"Missing chunks: {missing[:5]}")
    data = b"".join(parts[i] for i in range(total))
    if hashlib.sha256(data).hexdigest() != digest:
        raise P2PError("bad_chunk", "File hash mismatch")
    return data


# -- tunnel framing ----------------------------------------------------------

TUNNEL_OPEN = 1
TUNNEL_DATA = 2
TUNNEL_CLOSE = 3
TUNNEL_RESET = 4
TUNNEL_HEADER_BYTES = 9
TUNNEL_MAX_PAYLOAD = 64 * 1024
TUNNEL_MAX_TARGET = 64
TUNNEL_MAX_STREAM_ID = 0x7FFFFFFF


@dataclass(frozen=True)
class TunnelFrame:
    """A decoded tunnel frame.

    ``kind`` is one of ``open``/``data``/``close``/``reset``. ``target`` is set
    for open frames, ``reason`` for reset frames, and ``data`` for data frames.
    """

    type: int
    stream_id: int
    data: bytes = field(repr=False, default=b"")
    target: str = ""
    reason: str = ""

    @property
    def kind(self) -> str:
        return {
            TUNNEL_OPEN: "open",
            TUNNEL_DATA: "data",
            TUNNEL_CLOSE: "close",
            TUNNEL_RESET: "reset",
        }[self.type]


def _check_stream_id(stream_id: int) -> int:
    try:
        value = int(stream_id)
    except (TypeError, ValueError) as exc:
        raise P2PError("bad_tunnel", "Stream id is invalid") from exc
    if value < 1 or value > TUNNEL_MAX_STREAM_ID:
        raise P2PError("bad_tunnel", "Stream id is out of range")
    return value


def encode_tunnel_open(stream_id: int, target: str) -> bytes:
    """Open a stream. ``target`` must match the receiver's allowlist."""
    stream = _check_stream_id(stream_id)
    name = str(target or "").strip()
    if not name or len(name) > TUNNEL_MAX_TARGET:
        raise P2PError("bad_tunnel", "Tunnel target is invalid")
    payload = name.encode("utf-8")
    return (
        bytes([TUNNEL_OPEN])
        + stream.to_bytes(4, "big")
        + len(payload).to_bytes(4, "big")
        + payload
    )


def encode_tunnel_data(stream_id: int, data: bytes) -> bytes:
    """Wrap one chunk of stream bytes. Keep chunks at or below 64 KiB."""
    stream = _check_stream_id(stream_id)
    raw = bytes(data)
    if not raw:
        raise P2PError("bad_tunnel", "Tunnel data is empty")
    if len(raw) > TUNNEL_MAX_PAYLOAD:
        raise P2PError("bad_tunnel", "Tunnel chunk is too large")
    return (
        bytes([TUNNEL_DATA])
        + stream.to_bytes(4, "big")
        + len(raw).to_bytes(4, "big")
        + raw
    )


def encode_tunnel_close(stream_id: int) -> bytes:
    stream = _check_stream_id(stream_id)
    return bytes([TUNNEL_CLOSE]) + stream.to_bytes(4, "big") + (0).to_bytes(4, "big")


def encode_tunnel_reset(stream_id: int, reason: str = "") -> bytes:
    """Abort a stream; ``reason`` is a short machine-readable code."""
    stream = _check_stream_id(stream_id)
    text = str(reason or "")[:64].encode("utf-8")
    return (
        bytes([TUNNEL_RESET])
        + stream.to_bytes(4, "big")
        + len(text).to_bytes(4, "big")
        + text
    )


def decode_tunnel_frame(data: bytes) -> TunnelFrame:
    """Decode exactly one tunnel frame. Raises ``P2PError`` when malformed."""
    raw = bytes(data)
    if len(raw) < TUNNEL_HEADER_BYTES:
        raise P2PError("bad_tunnel", "Tunnel frame is truncated")
    kind = raw[0]
    if kind not in (TUNNEL_OPEN, TUNNEL_DATA, TUNNEL_CLOSE, TUNNEL_RESET):
        raise P2PError("bad_tunnel", "Unknown tunnel frame type")
    stream = _check_stream_id(int.from_bytes(raw[1:5], "big"))
    size = int.from_bytes(raw[5:9], "big")
    if size > TUNNEL_MAX_PAYLOAD:
        raise P2PError("bad_tunnel", "Tunnel frame is too large")
    if len(raw) != TUNNEL_HEADER_BYTES + size:
        raise P2PError("bad_tunnel", "Tunnel frame length mismatch")
    payload = raw[TUNNEL_HEADER_BYTES:]
    if kind == TUNNEL_OPEN:
        try:
            target = payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise P2PError("bad_tunnel", "Tunnel target is not UTF-8") from exc
        if not target or len(target) > TUNNEL_MAX_TARGET:
            raise P2PError("bad_tunnel", "Tunnel target is invalid")
        return TunnelFrame(type=kind, stream_id=stream, target=target)
    if kind == TUNNEL_DATA:
        if not payload:
            raise P2PError("bad_tunnel", "Tunnel data is empty")
        return TunnelFrame(type=kind, stream_id=stream, data=payload)
    if kind == TUNNEL_RESET:
        try:
            reason = payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise P2PError("bad_tunnel", "Tunnel reset reason is not UTF-8") from exc
        return TunnelFrame(type=kind, stream_id=stream, reason=reason)
    if payload:
        raise P2PError("bad_tunnel", "Close frame must not carry data")
    return TunnelFrame(type=kind, stream_id=stream)


def tunnel_stream_ids(odd: bool = True) -> Iterator[int]:
    """Allocate stream ids from one parity space (odd for the offerer)."""
    start = 1 if odd else 2
    value = start
    while value <= TUNNEL_MAX_STREAM_ID:
        yield value
        value += 2


# -- WebRTC session ----------------------------------------------------------

def _ice_servers(settings: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    cfg = (settings if settings is not None else load_settings()).get("p2p", {})
    if not isinstance(cfg, dict):
        cfg = {}
    raw_stun = cfg.get("stun") or ["stun:stun.l.google.com:19302"]
    if isinstance(raw_stun, str):
        raw_stun = [raw_stun]
    servers: list[dict[str, Any]] = []
    for item in raw_stun:
        if str(item or "").strip():
            servers.append({"urls": str(item).strip()})

    turn = cfg.get("turn", {})
    if isinstance(turn, dict) and turn.get("enabled"):
        host = str(turn.get("host") or "").strip()
        if not host:
            raise P2PError("turn_config_missing", "TURN enabled but host is empty")
        user = os.environ.get(str(turn.get("username_env") or "MAYA_TURN_USERNAME"), "")
        cred = os.environ.get(str(turn.get("credential_env") or "MAYA_TURN_CREDENTIAL"), "")
        if not user or not cred:
            raise P2PError("turn_credentials_missing", "TURN credentials are not set in the environment")
        urls = host if host.startswith(("turn:", "turns:")) else f"turn:{host}"
        servers.append({"urls": urls, "username": user, "credential": cred})
    return servers


def _rtc_configuration(aiortc: Any, servers: list[dict[str, Any]]) -> Any:
    """Translate ICE server dicts into aiortc's ``RTCConfiguration``.

    ``RTCPeerConnection`` only accepts a single ``configuration`` argument, so
    the plain dicts from ``_ice_servers`` have to be wrapped explicitly.
    Returns ``None`` when the backend exposes no configuration classes.
    """
    config_cls = getattr(aiortc, "RTCConfiguration", None)
    server_cls = getattr(aiortc, "RTCIceServer", None)
    if config_cls is None or server_cls is None:
        return None
    ice: list[Any] = []
    for item in servers:
        kwargs: dict[str, Any] = {"urls": item["urls"]}
        if item.get("username"):
            kwargs["username"] = str(item["username"])
        if item.get("credential"):
            kwargs["credential"] = str(item["credential"])
        ice.append(server_cls(**kwargs))
    return config_cls(iceServers=ice)


def _import_aiortc() -> Any:
    try:
        import aiortc  # type: ignore[import-not-found]
    except ImportError as exc:
        raise P2PError("aiortc_missing", "aiortc is not installed") from exc
    return aiortc


class P2PSession:
    """A single manual-signaled WebRTC session. No auto-connect, no cloud."""

    def __init__(
        self,
        identity: Identity | None = None,
        settings: dict[str, Any] | None = None,
        peer_public_key: str | None = None,
        device_name: str = "",
        on_binary: Callable[[str, bytes], None] | None = None,
        pin_store: PeerPinStore | None = None,
    ) -> None:
        self.identity = identity or IdentityStore().load_or_create()
        self.settings = settings if settings is not None else load_settings()
        self.device_name = device_name
        self._pin_store = pin_store
        pinned = pin_store.load() if pin_store is not None else {}
        self.peer_public_key = peer_public_key or str(pinned.get("public_key") or "")
        self.peer_fingerprint = ""
        self.peer_device_id = ""
        self.peer_device_name = ""
        self.on_message: Callable[[str, dict[str, Any]], None] | None = None
        self.on_binary = on_binary
        self.on_peer: Callable[[Signal], None] | None = None
        self._pc: Any | None = None
        self._channels: dict[str, Any] = {}
        self._state = "new"
        self._incoming: dict[str, bytes] = {}
        self._open_channels: set[str] = set()
        self._channel_events: dict[str, asyncio.Event] = {}
        self._expected_sid: str | None = None
        self._expected_peer_pub: str = self.peer_public_key
        self._offer_canonical: bytes | None = None

    @property
    def state(self) -> str:
        return self._state

    @property
    def offer_hash(self) -> str:
        if self._offer_canonical is None:
            return ""
        return hashlib.sha256(self._offer_canonical).hexdigest()

    @property
    def short_auth_string(self) -> str:
        """Six-hex SAS both devices derive from the two pinned public keys."""
        if not self.peer_public_key:
            return ""
        try:
            return short_auth_string(self.identity.public_key_b64, self.peer_public_key)
        except P2PError:
            return ""

    def _new_pc(self, aiortc: Any, *, create_channels: bool) -> Any:
        pc = aiortc.RTCPeerConnection(
            _rtc_configuration(aiortc, _ice_servers(self.settings))
        )
        pc.on("connectionstatechange", lambda: self._on_state(getattr(pc, "connectionState", "new")))
        pc.on("datachannel", self._on_datachannel)
        self._pc = pc
        self._state = "connecting"
        if create_channels:
            # Only the offerer creates channels. The answerer binds them through
            # ondatachannel; creating both sides duplicates every label.
            for name in CHANNELS:
                channel = pc.createDataChannel(name)
                self._bind_channel(channel)
        return pc

    def _on_state(self, raw: str) -> None:
        raw = str(raw or "new")
        if raw in {"connected"}:
            self._state = "connected"
        elif raw in {"failed", "disconnected", "closed"}:
            self._state = "failed" if raw == "disconnected" else raw
        else:
            self._state = "connecting"

    def _on_channel_open(self, label: str) -> None:
        self._open_channels.add(label)
        event = self._channel_events.get(label)
        if event is not None:
            event.set()

    def _on_channel_close(self, label: str) -> None:
        self._open_channels.discard(label)
        event = self._channel_events.get(label)
        if event is not None:
            event.set()

    def _bind_channel(self, channel: Any) -> None:
        label = str(getattr(channel, "label", "control"))

        def _message(data: Any) -> None:
            if isinstance(data, (bytes, bytearray)):
                if label == TUNNEL_CHANNEL:
                    if self.on_binary:
                        self.on_binary(label, bytes(data))
                    return
                previous = self._incoming.get(label, b"")
                self._incoming[label] = previous + bytes(data)
                while True:
                    parsed = decode_frame(self._incoming[label])
                    if parsed is None:
                        break
                    frame, remainder = parsed
                    self._incoming[label] = remainder
                    if self.on_message:
                        self.on_message(str(frame["channel"]), dict(frame["payload"]))
            elif isinstance(data, str):
                try:
                    obj = json.loads(data)
                except ValueError:
                    return
                if isinstance(obj, dict) and self.on_message:
                    self.on_message(label, obj)

        channel.on("open", lambda: self._on_channel_open(label))
        channel.on("message", _message)
        try:
            channel.on("close", lambda: self._on_channel_close(label))
        except Exception:  # pragma: no cover - older backends
            pass
        self._channels[label] = channel
        if str(getattr(channel, "readyState", "closed")) == "open":
            self._on_channel_open(label)

    def _on_datachannel(self, channel: Any) -> None:
        self._bind_channel(channel)

    async def _wait_ice(self, pc: Any) -> None:
        deadline = time.monotonic() + ICE_WAIT_SECONDS
        while getattr(pc, "iceGatheringState", "complete") != "complete":
            if time.monotonic() >= deadline:
                break
            await asyncio.sleep(0.05)

    def _sdp(self) -> str:
        if self._pc is None or getattr(self._pc, "localDescription", None) is None:
            raise P2PError("no_session", "No local session description")
        return str(self._pc.localDescription.sdp)

    async def _add_remote_candidates(self, pc: Any, sdp: str) -> None:
        """Non-trickle: add `a=candidate:` lines from the remote SDP."""
        candidate_cls = None
        try:
            from aiortc import RTCIceCandidate  # type: ignore[import-not-found]

            candidate_cls = RTCIceCandidate
        except Exception:  # pragma: no cover - fake backend in tests
            return
        for raw in sdp.splitlines():
            line = raw.strip()
            if not line.startswith("a=candidate:"):
                continue
            parts = line[len("a=candidate:") :].split()
            if len(parts) < 8:
                continue
            try:
                result = pc.addIceCandidate(
                    candidate_cls(
                        foundation=parts[0],
                        component=int(parts[1]),
                        protocol=parts[2],
                        priority=int(parts[3]),
                        ip=parts[4],
                        port=int(parts[5]),
                        type=parts[7],
                    )
                )
                if inspect.isawaitable(result):
                    await result
            except Exception:
                continue

    async def wait_channel_open(self, channel: str = TUNNEL_CHANNEL, timeout: float = 15.0) -> None:
        if channel in self._open_channels:
            return
        target = self._channels.get(channel)
        if target is not None and str(getattr(target, "readyState", "closed")) == "open":
            self._on_channel_open(channel)
            return
        event = self._channel_events.setdefault(channel, asyncio.Event())
        try:
            await asyncio.wait_for(event.wait(), timeout)
        except asyncio.TimeoutError as exc:
            raise P2PError("channel_timeout", f"Channel {channel} did not open") from exc
        if channel not in self._open_channels:
            raise P2PError("channel_closed", f"Channel {channel} is not open")

    async def _reset_peer(self) -> None:
        for channel in list(self._channels.values()):
            try:
                channel.close()
            except Exception:
                pass
        if self._pc is not None:
            try:
                await self._pc.close()
            except Exception:
                pass
        self._pc = None
        self._channels.clear()
        self._incoming.clear()
        self._open_channels.clear()
        self._channel_events.clear()

    async def create_offer(self) -> str:
        aiortc = _import_aiortc()
        await self._reset_peer()
        pc = self._new_pc(aiortc, create_channels=True)
        offer = await pc.createOffer()
        await pc.setLocalDescription(offer)
        await self._wait_ice(pc)
        sid = _b64u_encode(secrets.token_bytes(12))
        exp = int(time.time()) + SIGNAL_TTL_SECONDS
        self._expected_sid = sid
        payload, canonical = build_signal(
            self.identity,
            OFFER_KIND,
            self._sdp(),
            sid,
            exp,
            self.device_name,
        )
        self._offer_canonical = canonical
        return encode_signal(payload)

    async def accept_offer(self, offer_text: str) -> str:
        aiortc = _import_aiortc()
        offer = decode_signal(
            offer_text,
            OFFER_KIND,
            expected_peer_pub=self._expected_peer_pub or None,
            consume=True,
        )
        self._remember_peer(offer)
        await self._reset_peer()
        pc = self._new_pc(aiortc, create_channels=False)
        await pc.setRemoteDescription(
            aiortc.RTCSessionDescription(sdp=offer.sdp, type="offer")
        )
        await self._add_remote_candidates(pc, offer.sdp)
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        await self._wait_ice(pc)
        exp = int(time.time()) + SIGNAL_TTL_SECONDS
        payload, _ = build_signal(
            self.identity,
            ANSWER_KIND,
            self._sdp(),
            offer.sid,
            exp,
            self.device_name,
            offer_hash=hashlib.sha256(offer.canonical).hexdigest(),
        )
        return encode_signal(payload)

    async def accept_answer(self, answer_text: str) -> None:
        aiortc = _import_aiortc()
        if self._offer_canonical is None:
            raise P2PError("no_session", "No offer was created")
        answer = decode_signal(
            answer_text,
            ANSWER_KIND,
            expected_peer_pub=self._expected_peer_pub or None,
            expected_offer_hash=self.offer_hash,
            consume=True,
        )
        if self._expected_sid is not None and answer.sid != self._expected_sid:
            raise P2PError("sid_mismatch", "Answer session id does not match the offer")
        self._remember_peer(answer)
        pc = self._pc
        if pc is None:
            raise P2PError("no_session", "No offer was created")
        await pc.setRemoteDescription(
            aiortc.RTCSessionDescription(sdp=answer.sdp, type="answer")
        )
        await self._add_remote_candidates(pc, answer.sdp)
        # Do not claim connected here: wait for DTLS/ICE to finish.
        self._state = "connecting"

    def _remember_peer(self, signal: Signal) -> None:
        self.peer_public_key = signal.public_key_b64
        self.peer_fingerprint = signal.fingerprint
        self.peer_device_id = signal.device_id
        self.peer_device_name = signal.device_name
        if self._pin_store is not None:
            try:
                self._pin_store.save(
                    signal.device_id, signal.public_key_b64, signal.fingerprint
                )
            except (OSError, P2PError):
                # A read-only config directory must not break an established
                # session; the in-memory expected key still applies.
                pass
        if self.on_peer:
            self.on_peer(signal)

    def clear_peer_pin(self) -> None:
        """Forget the pinned peer after an explicit unpair/repair."""
        self.peer_public_key = ""
        self._expected_peer_pub = ""
        if self._pin_store is not None:
            self._pin_store.clear()

    def send(self, channel: str, payload: dict[str, Any]) -> None:
        if channel not in CHANNELS:
            raise P2PError("bad_channel", f"Unknown channel: {channel}")
        if channel == TUNNEL_CHANNEL:
            raise P2PError("bad_channel", "Use send_raw for tunnel frames")
        target = self._channels.get(channel)
        if target is None or str(getattr(target, "readyState", "closed")) != "open":
            raise P2PError("channel_closed", f"Channel {channel} is not open")
        target.send(encode_frame(channel, payload))

    def send_raw(self, channel: str, data: bytes) -> None:
        target = self._channels.get(channel)
        if target is None or str(getattr(target, "readyState", "closed")) != "open":
            raise P2PError("channel_closed", f"Channel {channel} is not open")
        target.send(bytes(data))

    def buffered_amount(self, channel: str = TUNNEL_CHANNEL) -> int:
        target = self._channels.get(channel)
        if target is None:
            return 0
        try:
            return int(getattr(target, "bufferedAmount", 0) or 0)
        except (TypeError, ValueError):
            return 0

    async def close(self) -> None:
        await self._reset_peer()
        self._state = "closed"
        self._expected_sid = None
        self._offer_canonical = None


__all__ = [
    "P2PError",
    "Identity",
    "IdentityStore",
    "PeerPinStore",
    "Invite",
    "P2PSession",
    "VERSION",
    "CHANNELS",
    "encode_payload",
    "decode_payload",
    "encode_invite",
    "decode_invite",
    "fingerprint",
    "encode_frame",
    "decode_frame",
    "chunk_file",
    "reassemble_chunks",
]
