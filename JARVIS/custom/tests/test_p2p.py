"""Tests for the local-first P2P core (identity, signed signaling, tunnel)."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import pytest

from custom.tools import p2p


def _identity(tmp_path: Path, name: str = "id.json") -> p2p.Identity:
    return p2p.IdentityStore(tmp_path / name).load_or_create()


# -- identity ----------------------------------------------------------------


def test_identity_persists_locally(tmp_path: Path) -> None:
    store = p2p.IdentityStore(tmp_path / "p2p_identity.json")
    first = store.load_or_create()
    second = store.load_or_create()

    assert first.device_id == second.device_id
    assert first.public_key_b64 == second.public_key_b64
    assert first.private_key_b64 == second.private_key_b64
    assert first.alg == "ec-p256"
    assert first.fingerprint == p2p.fingerprint(first.public_key_b64)
    assert len(first.fingerprint) == 32
    assert "private_key" in store.path.read_text(encoding="utf-8")


def test_identity_signs_and_verifies(tmp_path: Path) -> None:
    identity = _identity(tmp_path)
    data = b"maya tunnel transcript"
    signature = identity.sign(data)

    assert p2p.Identity.verify(identity.public_key_b64, signature, data)
    assert not p2p.Identity.verify(identity.public_key_b64, signature, data + b"!")
    other = _identity(tmp_path, "other.json")
    assert not p2p.Identity.verify(other.public_key_b64, signature, data)


def test_identity_migrates_old_file(tmp_path: Path) -> None:
    path = tmp_path / "id.json"
    path.write_text(
        json.dumps({"device_id": "old", "public_key": "abc", "private_key": "def"}),
        encoding="utf-8",
    )

    identity = p2p.IdentityStore(path).load_or_create()

    assert identity.alg == "ec-p256"
    assert identity.device_id != "old"
    assert list(tmp_path.glob("id.v2-*.bak"))
    assert json.loads(path.read_text(encoding="utf-8"))["alg"] == "ec-p256"


# -- invite ------------------------------------------------------------------


def test_invite_roundtrip_and_validation(tmp_path: Path) -> None:
    identity = _identity(tmp_path)
    store = p2p.IdentityStore(tmp_path / "id.json")
    invite = store.create_invite(host="10.0.0.5", port=8420, identity=identity)

    decoded = p2p.decode_invite(invite.to_text())
    assert decoded.device_id == identity.device_id
    assert decoded.code == invite.code
    assert decoded.host == "10.0.0.5"
    assert decoded.port == 8420

    tampered = replace(invite, fingerprint="0" * 32)
    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_invite(tampered.to_text())
    assert exc.value.code == "bad_fingerprint"

    expired = replace(invite, expires_at=int(time.time()) - 1)
    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_invite(expired.to_text())
    assert exc.value.code == "expired"


# -- signed signaling --------------------------------------------------------


def _offer(tmp_path: Path, name: str = "a.json", **kwargs) -> tuple[p2p.Identity, str]:
    identity = _identity(tmp_path, name)
    session = p2p.P2PSession(
        identity=identity,
        settings={"p2p": {"stun": [], "turn": {}}},
        device_name="laptop",
    )
    offer = asyncio.run(session.create_offer())
    return identity, offer


def test_signed_offer_verifies_and_binds_peer(tmp_path: Path) -> None:
    identity, offer = _offer(tmp_path)
    p2p.reset_replay_cache()

    signal = p2p.decode_signal(offer, p2p.OFFER_KIND)

    assert signal.public_key_b64 == identity.public_key_b64
    assert signal.fingerprint == identity.fingerprint
    assert signal.device_name == "laptop"
    assert p2p.fingerprint(signal.public_key_b64) == signal.fingerprint
    assert p2p.decode_payload(offer)["sig"]


def test_tampered_sdp_is_rejected(tmp_path: Path) -> None:
    _, offer = _offer(tmp_path)
    payload = p2p.decode_payload(offer)
    payload["sdp"] = payload["sdp"] + "\r\na=evil:1"

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_signal(p2p.encode_payload(payload), p2p.OFFER_KIND)
    assert exc.value.code == "bad_signature"


def test_expired_signal_is_rejected(tmp_path: Path) -> None:
    identity = _identity(tmp_path)
    payload, _ = p2p.build_signal(
        identity, p2p.OFFER_KIND, "v=0\r\noffer", "sid-1", int(time.time()) - 1
    )

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_signal(p2p.encode_payload(payload), p2p.OFFER_KIND)
    assert exc.value.code == "expired"


def test_replayed_signal_is_rejected(tmp_path: Path) -> None:
    _, offer = _offer(tmp_path)
    p2p.reset_replay_cache()

    p2p.decode_signal(offer, p2p.OFFER_KIND)
    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_signal(offer, p2p.OFFER_KIND)
    assert exc.value.code == "replayed"


def test_peer_pinning_rejects_unknown_key(tmp_path: Path) -> None:
    _, offer = _offer(tmp_path)
    stranger = _identity(tmp_path, "stranger.json")
    session = p2p.P2PSession(
        identity=stranger,
        settings={"p2p": {"stun": [], "turn": {}}},
        peer_public_key="not-the-offerer",
    )

    with pytest.raises(p2p.P2PError) as exc:
        asyncio.run(session.accept_offer(offer))
    assert exc.value.code == "peer_mismatch"


def test_answer_must_match_offer_hash(tmp_path: Path) -> None:
    caller = _identity(tmp_path, "caller.json")
    callee = _identity(tmp_path, "callee.json")
    _, offer = _offer(tmp_path, "caller.json")
    payload, _ = p2p.build_signal(
        callee,
        p2p.ANSWER_KIND,
        "v=0\r\nanswer",
        "sid-answer",
        int(time.time()) + 60,
        offer_hash="0" * 64,
    )

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_signal(
            p2p.encode_payload(payload),
            p2p.ANSWER_KIND,
            expected_offer_hash="1" * 64,
        )
    assert exc.value.code == "offer_mismatch"


def test_wrong_expected_kind_is_rejected(tmp_path: Path) -> None:
    identity = _identity(tmp_path)
    payload, _ = p2p.build_signal(
        identity, p2p.OFFER_KIND, "v=0\r\noffer", "sid-kind", int(time.time()) + 60
    )

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_signal(p2p.encode_payload(payload), p2p.ANSWER_KIND)
    assert exc.value.code == "bad_signal"


def test_signature_from_a_different_key_is_rejected(tmp_path: Path) -> None:
    signer = _identity(tmp_path, "signer.json")
    impostor = _identity(tmp_path, "impostor.json")
    payload, _ = p2p.build_signal(
        signer, p2p.OFFER_KIND, "v=0\r\noffer", "sid-sig", int(time.time()) + 60
    )
    # Claim the impostor's identity but keep the signer's signature.
    payload["pub"] = impostor.public_key_b64
    payload["fp"] = impostor.fingerprint

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_signal(p2p.encode_payload(payload), p2p.OFFER_KIND)
    assert exc.value.code == "bad_signature"


def test_answer_requires_a_full_offer_hash(tmp_path: Path) -> None:
    identity = _identity(tmp_path)
    payload, _ = p2p.build_signal(
        identity,
        p2p.ANSWER_KIND,
        "v=0\r\nanswer",
        "sid-hash",
        int(time.time()) + 60,
        offer_hash="abc",
    )

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_signal(p2p.encode_payload(payload), p2p.ANSWER_KIND)
    assert exc.value.code == "bad_signal"


def test_short_auth_string_is_stable_and_symmetric(tmp_path: Path) -> None:
    first = _identity(tmp_path, "first.json")
    second = _identity(tmp_path, "second.json")

    sas = p2p.short_auth_string(first.public_key_b64, second.public_key_b64)
    assert sas == p2p.short_auth_string(second.public_key_b64, first.public_key_b64)
    assert len(sas) == 7 and sas[3] == "-"


# -- framing -----------------------------------------------------------------


def test_frame_partial_and_remainder() -> None:
    first = p2p.encode_frame("chat", {"text": "one"})
    second = p2p.encode_frame("control", {"action": "ping"})
    stream = first + second

    assert p2p.decode_frame(stream[:3]) is None
    frame, remainder = p2p.decode_frame(stream)  # type: ignore[misc]
    assert frame["channel"] == "chat"
    assert frame["payload"] == {"text": "one"}
    next_frame, rest = p2p.decode_frame(remainder)  # type: ignore[misc]
    assert next_frame["channel"] == "control"
    assert rest == b""


def test_frame_rejects_bad_length() -> None:
    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_frame((0).to_bytes(4, "big"))
    assert exc.value.code == "bad_frame"


def test_file_chunk_roundtrip_and_missing_chunk(tmp_path: Path) -> None:
    path = tmp_path / "note.txt"
    payload = b"maya p2p local file test" * 500
    path.write_bytes(payload)

    frames = list(p2p.chunk_file(path, "cid-1", chunk_size=512))
    assert len(frames) > 1
    assert p2p.reassemble_chunks(frames) == payload

    with pytest.raises(p2p.P2PError) as exc:
        p2p.reassemble_chunks(frames[:-1])
    assert exc.value.code == "bad_chunk"


# -- tunnel codec ------------------------------------------------------------


def test_tunnel_frames_roundtrip() -> None:
    opened = p2p.decode_tunnel_frame(p2p.encode_tunnel_open(1, "api"))
    assert (opened.kind, opened.stream_id, opened.target) == ("open", 1, "api")

    data = p2p.decode_tunnel_frame(p2p.encode_tunnel_data(3, b"hello"))
    assert (data.kind, data.stream_id, data.data) == ("data", 3, b"hello")

    closed = p2p.decode_tunnel_frame(p2p.encode_tunnel_close(5))
    assert (closed.kind, closed.stream_id, closed.data) == ("close", 5, b"")

    reset = p2p.decode_tunnel_frame(p2p.encode_tunnel_reset(7, "refused"))
    assert (reset.kind, reset.stream_id, reset.reason) == ("reset", 7, "refused")


def test_tunnel_rejects_bad_frames() -> None:
    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_tunnel_frame(b"\x02\x00\x00")
    assert exc.value.code == "bad_tunnel"

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_tunnel_frame(p2p.encode_tunnel_data(1, b"abc")[:-1])
    assert exc.value.code == "bad_tunnel"

    with pytest.raises(p2p.P2PError) as exc:
        p2p.encode_tunnel_data(1, b"x" * (p2p.TUNNEL_MAX_PAYLOAD + 1))
    assert exc.value.code == "bad_tunnel"

    with pytest.raises(p2p.P2PError) as exc:
        p2p.encode_tunnel_open(0, "api")
    assert exc.value.code == "bad_tunnel"


def test_tunnel_open_rejects_empty_and_oversized_targets() -> None:
    with pytest.raises(p2p.P2PError) as exc:
        p2p.encode_tunnel_open(1, "")
    assert exc.value.code == "bad_tunnel"

    with pytest.raises(p2p.P2PError) as exc:
        p2p.encode_tunnel_open(1, "   ")
    assert exc.value.code == "bad_tunnel"

    with pytest.raises(p2p.P2PError) as exc:
        p2p.encode_tunnel_open(1, "a" * (p2p.TUNNEL_MAX_TARGET + 1))
    assert exc.value.code == "bad_tunnel"

    # The decoder must reject the same frames, not only the encoder.
    empty_open = bytes([p2p.TUNNEL_OPEN]) + (1).to_bytes(4, "big") + (0).to_bytes(4, "big")
    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_tunnel_frame(empty_open)
    assert exc.value.code == "bad_tunnel"

    long_target = ("a" * (p2p.TUNNEL_MAX_TARGET + 1)).encode("utf-8")
    oversized_open = (
        bytes([p2p.TUNNEL_OPEN])
        + (1).to_bytes(4, "big")
        + len(long_target).to_bytes(4, "big")
        + long_target
    )
    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_tunnel_frame(oversized_open)
    assert exc.value.code == "bad_tunnel"


def test_tunnel_close_must_not_carry_a_payload() -> None:
    frame = (
        bytes([p2p.TUNNEL_CLOSE])
        + (3).to_bytes(4, "big")
        + (3).to_bytes(4, "big")
        + b"bye"
    )

    with pytest.raises(p2p.P2PError) as exc:
        p2p.decode_tunnel_frame(frame)
    assert exc.value.code == "bad_tunnel"


def test_tunnel_stream_ids_are_unique_per_side() -> None:
    odd = p2p.tunnel_stream_ids(odd=True)
    even = p2p.tunnel_stream_ids(odd=False)

    assert [next(odd) for _ in range(3)] == [1, 3, 5]
    assert [next(even) for _ in range(3)] == [2, 4, 6]


# -- WebRTC session (fake aiortc) --------------------------------------------


class _FakeChannel:
    def __init__(self, label: str) -> None:
        self.label = label
        self.readyState = "open"
        self.bufferedAmount = 0
        self.handlers: dict[str, object] = {}
        self.sent: list[bytes] = []

    def on(self, event: str, handler: object) -> None:
        self.handlers[event] = handler

    def send(self, data: bytes) -> None:
        self.sent.append(data)

    def close(self) -> None:
        self.readyState = "closed"


class _FakeDescription:
    def __init__(self, sdp: str, type: str) -> None:
        self.sdp = sdp
        self.type = type


class _FakeIceServer:
    def __init__(
        self,
        urls: str | list[str],
        username: str | None = None,
        credential: str | None = None,
    ) -> None:
        self.urls = urls
        self.username = username
        self.credential = credential


class _FakeConfiguration:
    def __init__(self, iceServers: list[_FakeIceServer] | None = None) -> None:
        self.iceServers = iceServers or []


class _FakePeerConnection:
    # Mirrors aiortc 1.17: the only argument is an RTCConfiguration.
    def __init__(self, configuration: _FakeConfiguration | None = None) -> None:
        self.configuration = configuration
        self.iceGatheringState = "complete"
        self.connectionState = "new"
        self.localDescription: _FakeDescription | None = None
        self.remoteDescription: _FakeDescription | None = None
        self.handlers: dict[str, object] = {}
        self.channels: dict[str, _FakeChannel] = {}

    def on(self, event: str, handler: object) -> None:
        self.handlers[event] = handler

    def createDataChannel(self, label: str) -> _FakeChannel:
        channel = _FakeChannel(label)
        self.channels[label] = channel
        return channel

    async def createOffer(self) -> _FakeDescription:
        return _FakeDescription("v=0\r\noffer", "offer")

    async def createAnswer(self) -> _FakeDescription:
        return _FakeDescription("v=0\r\nanswer", "answer")

    async def setLocalDescription(self, description: _FakeDescription) -> None:
        self.localDescription = description

    async def setRemoteDescription(self, description: _FakeDescription) -> None:
        self.remoteDescription = description

    async def close(self) -> None:
        self.connectionState = "closed"


def _fake_aiortc() -> ModuleType:
    module = ModuleType("aiortc")
    module.RTCPeerConnection = _FakePeerConnection  # type: ignore[attr-defined]
    module.RTCSessionDescription = _FakeDescription  # type: ignore[attr-defined]
    module.RTCConfiguration = _FakeConfiguration  # type: ignore[attr-defined]
    module.RTCIceServer = _FakeIceServer  # type: ignore[attr-defined]
    return module


def test_new_pc_wraps_ice_servers_in_rtc_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "aiortc", _fake_aiortc())
    settings = {"p2p": {"stun": ["stun:example.test:3478"], "turn": {}}}
    session = p2p.P2PSession(identity=_identity(tmp_path), settings=settings)

    pc = session._new_pc(sys.modules["aiortc"], create_channels=False)

    assert [server.urls for server in pc.configuration.iceServers] == [
        "stun:example.test:3478"
    ]


def test_new_pc_opens_against_real_aiortc(tmp_path: Path) -> None:
    """Guard the real constructor signature, which takes one RTCConfiguration."""
    aiortc = pytest.importorskip("aiortc")
    settings = {"p2p": {"stun": ["stun:example.test:3478"], "turn": {}}}

    configuration = p2p._rtc_configuration(aiortc, p2p._ice_servers(settings))
    assert [server.urls for server in configuration.iceServers] == [
        "stun:example.test:3478"
    ]

    async def run() -> set[str]:
        session = p2p.P2PSession(identity=_identity(tmp_path), settings=settings)
        pc = session._new_pc(aiortc, create_channels=True)
        try:
            return set(session._channels)
        finally:
            await pc.close()

    assert asyncio.run(run()) == set(p2p.CHANNELS)


def test_missing_aiortc_fails_cleanly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "aiortc", None)
    session = p2p.P2PSession(
        identity=_identity(tmp_path), settings={"p2p": {"stun": [], "turn": {}}}
    )

    with pytest.raises(p2p.P2PError) as exc:
        asyncio.run(session.create_offer())
    assert exc.value.code == "aiortc_missing"


def test_manual_offer_answer_and_send(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "aiortc", _fake_aiortc())
    p2p.reset_replay_cache()
    settings = {"p2p": {"stun": ["stun:example.test:3478"], "turn": {}}}
    caller = p2p.P2PSession(
        identity=_identity(tmp_path, "caller.json"), settings=settings, device_name="phone"
    )
    callee = p2p.P2PSession(
        identity=_identity(tmp_path, "callee.json"), settings=settings, device_name="laptop"
    )

    offer = asyncio.run(caller.create_offer())
    answer = asyncio.run(callee.accept_offer(offer))
    asyncio.run(caller.accept_answer(answer))

    assert p2p.decode_payload(offer)["kind"] == p2p.OFFER_KIND
    assert p2p.decode_payload(answer)["kind"] == p2p.ANSWER_KIND
    assert callee.peer_device_name == "phone"
    assert caller.peer_device_name == "laptop"
    assert caller.short_auth_string
    assert caller.short_auth_string == callee.short_auth_string
    assert caller.state == "connecting"

    caller._pc.connectionState = "connected"  # type: ignore[union-attr]
    caller._pc.handlers["connectionstatechange"]()  # type: ignore[union-attr]
    assert caller.state == "connected"

    caller.send("chat", {"text": "hi"})
    assert caller._channels["chat"].sent  # type: ignore[attr-defined]

    caller.send_raw("tunnel", p2p.encode_tunnel_data(1, b"bytes"))
    assert caller._channels["tunnel"].sent == [p2p.encode_tunnel_data(1, b"bytes")]

    asyncio.run(caller.close())
    assert caller.state == "closed"


def test_peer_pin_persists_and_rejects_a_different_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "aiortc", _fake_aiortc())
    p2p.reset_replay_cache()
    settings = {"p2p": {"stun": [], "turn": {}}}
    laptop_pin = p2p.PeerPinStore(tmp_path / "laptop_pin.json")
    phone_pin = p2p.PeerPinStore(tmp_path / "phone_pin.json")
    laptop = p2p.P2PSession(
        identity=_identity(tmp_path, "laptop.json"),
        settings=settings,
        pin_store=laptop_pin,
    )
    phone = p2p.P2PSession(
        identity=_identity(tmp_path, "phone.json"),
        settings=settings,
        pin_store=phone_pin,
    )

    offer = asyncio.run(laptop.create_offer())
    answer = asyncio.run(phone.accept_offer(offer))
    asyncio.run(laptop.accept_answer(answer))

    assert phone_pin.load()["public_key"] == laptop.identity.public_key_b64
    assert laptop_pin.load()["public_key"] == phone.identity.public_key_b64

    stranger = p2p.P2PSession(
        identity=_identity(tmp_path, "stranger.json"), settings=settings
    )
    phone_again = p2p.P2PSession(
        identity=phone.identity, settings=settings, pin_store=phone_pin
    )
    with pytest.raises(p2p.P2PError) as exc:
        asyncio.run(phone_again.accept_offer(asyncio.run(stranger.create_offer())))
    assert exc.value.code == "peer_mismatch"

    # Explicit unpair/repair clears the pin and allows the new key.
    phone_again.clear_peer_pin()
    assert phone_pin.load() == {}
    asyncio.run(phone_again.accept_offer(asyncio.run(stranger.create_offer())))
    assert phone_pin.load()["public_key"] == stranger.identity.public_key_b64


def test_peer_pin_store_ignores_corrupt_files(tmp_path: Path) -> None:
    path = tmp_path / "p2p_peer.json"
    path.write_text("{not-json", encoding="utf-8")
    assert p2p.PeerPinStore(path).load() == {}

    path.write_text(
        json.dumps({"public_key": "abc", "fingerprint": "0" * 32}),
        encoding="utf-8",
    )
    assert p2p.PeerPinStore(path).load() == {}


def test_real_loopback_offer_answer_connects_directly(tmp_path: Path) -> None:
    """Real aiortc over loopback: DTLS SDP, direct candidates, open tunnel."""
    pytest.importorskip("aiortc")
    p2p.reset_replay_cache()
    settings = {"p2p": {"stun": [], "turn": {}}}
    caller = p2p.P2PSession(
        identity=_identity(tmp_path, "caller-real.json"),
        settings=settings,
        device_name="phone",
    )
    callee = p2p.P2PSession(
        identity=_identity(tmp_path, "callee-real.json"),
        settings=settings,
        device_name="laptop",
    )

    async def run() -> None:
        offer = await caller.create_offer()
        sdp = str(p2p.decode_payload(offer)["sdp"])
        assert "a=fingerprint:sha-256" in sdp
        assert "a=candidate:" in sdp
        assert "typ relay" not in sdp

        answer = await callee.accept_offer(offer)
        await caller.accept_answer(answer)
        await caller.wait_channel_open("tunnel", timeout=15.0)
        await callee.wait_channel_open("tunnel", timeout=15.0)

        assert caller.short_auth_string
        assert caller.short_auth_string == callee.short_auth_string
        assert caller.peer_fingerprint == callee.identity.fingerprint
        assert caller.peer_device_id == callee.identity.device_id

        received: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()

        def on_binary(_channel: str, data: bytes) -> None:
            if not received.done():
                received.set_result(data)

        callee.on_binary = on_binary
        caller.send_raw("tunnel", p2p.encode_tunnel_data(2, b"direct-bytes"))
        frame = p2p.decode_tunnel_frame(await asyncio.wait_for(received, timeout=5.0))
        assert frame.kind == "data"
        assert frame.stream_id == 2
        assert frame.data == b"direct-bytes"

    try:
        asyncio.run(run())
    finally:
        asyncio.run(caller.close())
        asyncio.run(callee.close())


def test_disconnect_and_reconnect_rebuilds_a_fresh_peer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "aiortc", _fake_aiortc())
    p2p.reset_replay_cache()
    session = p2p.P2PSession(
        identity=_identity(tmp_path), settings={"p2p": {"stun": [], "turn": {}}}
    )

    async def run() -> None:
        first_offer = await session.create_offer()
        first_pc = session._pc
        first_channels = dict(session._channels)
        assert set(first_channels) == set(p2p.CHANNELS)

        # A network drop is surfaced as "failed" instead of pretending to work.
        first_pc.connectionState = "disconnected"  # type: ignore[union-attr]
        first_pc.handlers["connectionstatechange"]()  # type: ignore[union-attr]
        assert session.state == "failed"

        # Reconnecting is explicit: a new offer tears down the dead peer.
        second_offer = await session.create_offer()
        assert second_offer != first_offer
        assert session._pc is not first_pc
        assert set(session._channels) == set(p2p.CHANNELS)
        assert all(channel.readyState == "closed" for channel in first_channels.values())
        assert session.state == "connecting"

        await session.close()
        assert session.state == "closed"
        assert session._pc is None
        assert session._channels == {}

    asyncio.run(run())


def test_answer_sid_mismatch_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "aiortc", _fake_aiortc())
    p2p.reset_replay_cache()
    identity = _identity(tmp_path)
    session = p2p.P2PSession(
        identity=identity, settings={"p2p": {"stun": [], "turn": {}}}
    )

    asyncio.run(session.create_offer())
    payload, _ = p2p.build_signal(
        identity,
        p2p.ANSWER_KIND,
        "v=0\r\nanswer",
        "different-session",
        int(time.time()) + 60,
        offer_hash=session.offer_hash,
    )

    with pytest.raises(p2p.P2PError) as exc:
        asyncio.run(session.accept_answer(p2p.encode_payload(payload)))
    assert exc.value.code == "sid_mismatch"


def test_turn_requires_env_credentials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAYA_TURN_USERNAME", raising=False)
    monkeypatch.delenv("MAYA_TURN_CREDENTIAL", raising=False)
    settings = {
        "p2p": {
            "stun": [],
            "turn": {"enabled": True, "host": "turn.example.test:3478"},
        }
    }
    with pytest.raises(p2p.P2PError) as exc:
        p2p._ice_servers(settings)
    assert exc.value.code == "turn_credentials_missing"
