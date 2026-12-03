"""Tests for the loopback tunnel bridge (allowlist, pumping, cleanup)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

import pytest

from custom.tools import p2p, p2p_tunnel


class _FakeSession:
    """Minimal stand-in for the parts of ``P2PSession`` the bridge uses."""

    def __init__(self, buffered: int = 0) -> None:
        self.sent: list[tuple[str, bytes]] = []
        self.buffered = buffered
        self.closed = False

    def send_raw(self, channel: str, data: bytes) -> None:
        if self.closed:
            raise p2p.P2PError("channel_closed", "Channel is closed")
        self.sent.append((channel, bytes(data)))

    def buffered_amount(self, channel: str = p2p.TUNNEL_CHANNEL) -> int:
        return self.buffered

    def frames(self) -> list[p2p.TunnelFrame]:
        return [p2p.decode_tunnel_frame(data) for _, data in self.sent]


class _FakeWriter:
    def __init__(self) -> None:
        self.data = bytearray()
        self.closed = False
        self.eof = False

    def write(self, chunk: bytes) -> None:
        self.data += chunk

    async def drain(self) -> None:
        return None

    def can_write_eof(self) -> bool:
        return True

    def write_eof(self) -> None:
        self.eof = True

    def close(self) -> None:
        self.closed = True


class _FakeReader:
    def __init__(self, chunks: list[bytes] | None = None) -> None:
        self.chunks = list(chunks or [])
        self.blocked = asyncio.Event()

    async def read(self, size: int) -> bytes:
        if self.chunks:
            return self.chunks.pop(0)
        await self.blocked.wait()
        return b""


def _fake_connect(
    chunks: list[bytes] | None = None,
) -> tuple[Callable[[str, int], Awaitable[tuple[object, object]]], list[_FakeWriter]]:
    writers: list[_FakeWriter] = []

    async def connect(host: str, port: int) -> tuple[object, object]:
        assert host == "127.0.0.1"
        writer = _FakeWriter()
        writers.append(writer)
        return _FakeReader(chunks), writer

    return connect, writers


async def _wait_for(predicate: Callable[[], bool], timeout: float = 3.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition was not reached in time")


def _bridge(session: _FakeSession, **kwargs: object) -> p2p_tunnel.TunnelBridge:
    options = {
        "targets": {"phone": ("127.0.0.1", 8421)},
        "remote_target": None,
        "idle_timeout": 60.0,
    }
    options.update(kwargs)
    return p2p_tunnel.TunnelBridge(session, **options)  # type: ignore[arg-type]


# -- allowlist ---------------------------------------------------------------


def test_default_targets_are_loopback_only() -> None:
    assert p2p_tunnel.TUNNEL_TARGETS == {
        "api": ("127.0.0.1", 8420),
        "phone": ("127.0.0.1", 8421),
    }
    assert p2p_tunnel.TUNNEL_BIND == "127.0.0.1"


def test_open_for_unknown_target_is_refused() -> None:
    session = _FakeSession()
    bridge = _bridge(session)

    async def run() -> None:
        await bridge.handle_frame(p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=4, target="telnet"))

    asyncio.run(run())

    frames = session.frames()
    assert [frame.kind for frame in frames] == ["reset"]
    assert frames[0].reason == "refused"
    assert frames[0].stream_id == 4
    assert bridge.active_streams == 0


def test_start_rejects_a_target_outside_the_allowlist() -> None:
    bridge = _bridge(_FakeSession())

    with pytest.raises(p2p.P2PError) as exc:
        asyncio.run(bridge.start("telnet"))
    assert exc.value.code == "tunnel_target_unknown"


def test_start_without_a_target_fails() -> None:
    bridge = _bridge(_FakeSession())

    with pytest.raises(p2p.P2PError) as exc:
        asyncio.run(bridge.start())
    assert exc.value.code == "tunnel_target_missing"


# -- pumping -----------------------------------------------------------------


def test_open_pumps_allowlisted_loopback_in_both_directions() -> None:
    async def run() -> None:
        received = bytearray()

        async def echo(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            try:
                while True:
                    chunk = await reader.read(65536)
                    if not chunk:
                        break
                    received.extend(chunk)
                    writer.write(chunk)
                    await writer.drain()
            finally:
                writer.close()

        server = await asyncio.start_server(echo, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        session = _FakeSession()
        bridge = _bridge(session, targets={"phone": ("127.0.0.1", port)})
        try:
            await bridge.handle_frame(
                p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
            )
            await _wait_for(lambda: bridge.active_streams == 1)

            # remote -> local: DATA is written into the loopback socket
            await bridge.handle_frame(
                p2p.TunnelFrame(type=p2p.TUNNEL_DATA, stream_id=2, data=b"ping")
            )

            # local -> remote: the echo reply is sent back as a DATA frame
            await _wait_for(lambda: any(frame.kind == "data" for frame in session.frames()))
            data = [frame for frame in session.frames() if frame.kind == "data"]
            assert data[0].stream_id == 2
            assert data[0].data == b"ping"
            assert isinstance(received, bytearray)
        finally:
            await bridge.stop()
            server.close()
            await server.wait_closed()

    asyncio.run(run())


def test_remote_eof_sends_close_and_drops_the_stream() -> None:
    connect, writers = _fake_connect([b"hello", b""])
    session = _FakeSession()
    bridge = _bridge(session, connect=connect)

    async def run() -> None:
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )
        await _wait_for(lambda: [f.kind for f in session.frames()] == ["data", "close"])
        await _wait_for(lambda: bridge.active_streams == 0)
        assert writers[0].closed

    asyncio.run(run())


def test_peer_close_stops_the_local_socket() -> None:
    connect, writers = _fake_connect()
    session = _FakeSession()
    bridge = _bridge(session, connect=connect)

    async def run() -> None:
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )
        await _wait_for(lambda: bridge.active_streams == 1)
        await bridge.handle_frame(p2p.TunnelFrame(type=p2p.TUNNEL_CLOSE, stream_id=2))
        assert bridge.active_streams == 0
        assert writers[0].closed

    asyncio.run(run())


def test_peer_reset_drops_the_local_socket() -> None:
    connect, writers = _fake_connect()
    bridge = _bridge(_FakeSession(), connect=connect)

    async def run() -> None:
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )
        await _wait_for(lambda: bridge.active_streams == 1)
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_RESET, stream_id=2, reason="idle")
        )
        assert bridge.active_streams == 0
        assert writers[0].closed

    asyncio.run(run())


def test_data_for_an_unknown_stream_is_reset() -> None:
    session = _FakeSession()
    bridge = _bridge(session)

    async def run() -> None:
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_DATA, stream_id=6, data=b"x")
        )

    asyncio.run(run())

    frames = session.frames()
    assert [frame.kind for frame in frames] == ["reset"]
    assert frames[0].reason == "unknown_stream"


# -- stream ids and limits ---------------------------------------------------


def test_duplicate_stream_id_is_reset_without_stealing_the_original() -> None:
    connect, writers = _fake_connect()
    session = _FakeSession()
    bridge = _bridge(session, connect=connect)

    async def run() -> None:
        open_frame = p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        await bridge.handle_frame(open_frame)
        await _wait_for(lambda: bridge.active_streams == 1)
        await bridge.handle_frame(open_frame)

        frames = session.frames()
        assert [frame.kind for frame in frames] == ["reset"]
        assert frames[0].reason == "duplicate_stream"
        assert bridge.active_streams == 1
        assert len(writers) == 1
        assert not writers[0].closed

    asyncio.run(run())


def test_concurrent_stream_limit_is_enforced() -> None:
    connect, writers = _fake_connect()
    session = _FakeSession()
    bridge = _bridge(session, connect=connect, max_streams=2)

    async def run() -> None:
        for stream_id in (2, 4):
            await bridge.handle_frame(
                p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=stream_id, target="phone"),
            )
            await _wait_for(lambda: bridge.active_streams == stream_id // 2)

        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=6, target="phone")
        )

        frames = session.frames()
        assert [frame.kind for frame in frames] == ["reset"]
        assert frames[0].reason == "busy"
        assert frames[0].stream_id == 6
        assert bridge.active_streams == 2
        assert len(writers) == 2

    asyncio.run(run())


def test_connect_failure_is_reported_as_reset() -> None:
    async def connect(host: str, port: int) -> tuple[object, object]:
        raise ConnectionRefusedError("nobody home")

    session = _FakeSession()
    bridge = _bridge(session, connect=connect)

    async def run() -> None:
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )

    asyncio.run(run())

    frames = session.frames()
    assert [frame.kind for frame in frames] == ["reset"]
    assert frames[0].reason == "connect_failed"
    assert bridge.active_streams == 0


def test_idle_streams_are_reaped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(p2p_tunnel, "TUNNEL_REAP_INTERVAL", 0.02)
    connect, writers = _fake_connect()
    session = _FakeSession()
    bridge = _bridge(session, connect=connect, idle_timeout=5.0)

    async def run() -> None:
        await bridge.start("phone")
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )
        await _wait_for(lambda: bridge.active_streams == 1)
        stream = bridge._streams[2]
        stream.last_active = time.monotonic() - 10.0

        await _wait_for(lambda: [f.kind for f in session.frames()] == ["reset"])
        assert session.frames()[0].reason == "idle"
        assert writers[0].closed
        await bridge.stop()

    asyncio.run(run())


# -- backpressure ------------------------------------------------------------


def test_backpressure_waits_until_the_channel_drains() -> None:
    session = _FakeSession(buffered=10_000)
    bridge = _bridge(session, buffer_high=1000, buffer_low=100, stall_timeout=1.0)

    async def run() -> None:
        waiter = asyncio.ensure_future(bridge._wait_writable())
        await asyncio.sleep(0.05)
        assert not waiter.done()
        session.buffered = 0
        await asyncio.wait_for(waiter, timeout=2.0)

    asyncio.run(run())


def test_stalled_channel_resets_the_stream() -> None:
    session = _FakeSession(buffered=10_000)
    connect, writers = _fake_connect([b"payload", b""])
    bridge = _bridge(
        session,
        connect=connect,
        buffer_high=1000,
        stall_timeout=0.1,
    )

    async def run() -> None:
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )
        await _wait_for(lambda: any(f.kind == "reset" for f in session.frames()))
        reset = [f for f in session.frames() if f.kind == "reset"][0]
        assert reset.reason == "stalled"
        assert not [f for f in session.frames() if f.kind == "data"]
        assert writers[0].closed

    asyncio.run(run())


# -- listener ----------------------------------------------------------------


def test_listener_forwards_a_local_client_to_the_peer() -> None:
    session = _FakeSession()
    bridge = _bridge(session)

    async def run() -> None:
        port = await bridge.start("phone")
        assert port > 0
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"GET / HTTP/1.1")
        await writer.drain()
        writer.write_eof()
        assert await asyncio.wait_for(reader.read(), timeout=3.0) == b""
        writer.close()

        await _wait_for(lambda: len(session.sent) >= 3)
        frames = session.frames()
        assert [frame.kind for frame in frames] == ["open", "data", "close"]
        assert frames[0].target == "phone"
        assert frames[0].stream_id % 2 == 1  # offerer uses odd ids
        assert frames[1].data == b"GET / HTTP/1.1"
        await bridge.stop()

    asyncio.run(run())


def test_listener_refuses_extra_clients_beyond_the_limit() -> None:
    session = _FakeSession()
    connect, _ = _fake_connect()
    bridge = _bridge(session, connect=connect, max_streams=1)

    async def run() -> None:
        port = await bridge.start("phone")
        first_reader, first_writer = await asyncio.open_connection("127.0.0.1", port)
        await _wait_for(lambda: bridge.active_streams == 1)

        second_reader, second_writer = await asyncio.open_connection("127.0.0.1", port)
        assert await asyncio.wait_for(second_reader.read(), timeout=3.0) == b""
        second_writer.close()

        assert bridge.active_streams == 1
        first_writer.close()
        await bridge.stop()

    asyncio.run(run())


def test_local_client_is_dropped_when_the_channel_is_closed() -> None:
    session = _FakeSession()
    session.closed = True
    bridge = _bridge(session)

    async def run() -> None:
        port = await bridge.start("phone")
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        assert await asyncio.wait_for(reader.read(), timeout=3.0) == b""
        writer.close()
        assert bridge.active_streams == 0
        await bridge.stop()

    asyncio.run(run())


# -- frame intake ------------------------------------------------------------


def test_handle_binary_rejects_malformed_frames(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _bridge(_FakeSession())

    with pytest.raises(p2p.P2PError) as exc:
        bridge.handle_binary(b"\x09\x00\x00")
    assert exc.value.code == "bad_tunnel"


def test_handle_binary_accepts_a_valid_frame() -> None:
    session = _FakeSession()
    bridge = _bridge(session)

    async def run() -> None:
        bridge.handle_binary(p2p.encode_tunnel_reset(3, "nope"))
        await asyncio.sleep(0.05)
        assert bridge.active_streams == 0

    asyncio.run(run())


def test_abort_drops_every_stream() -> None:
    session = _FakeSession()
    connect, writers = _fake_connect()
    bridge = _bridge(session, connect=connect)

    async def run() -> None:
        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )
        await _wait_for(lambda: bridge.active_streams == 1)
        bridge.abort()
        assert bridge.active_streams == 0
        assert writers[0].closed

    asyncio.run(run())


def test_bridge_can_restart_after_stop() -> None:
    """A dropped session can be replaced without reusing dead listener state."""
    session = _FakeSession()
    connect, _ = _fake_connect()
    bridge = _bridge(session, connect=connect, port=0)

    async def run() -> None:
        first = await bridge.start("phone")
        assert first > 0
        assert bridge.listening

        await bridge.stop()
        assert not bridge.listening
        assert bridge.active_streams == 0

        second = await bridge.start("phone")
        assert second > 0
        assert bridge.listening

        await bridge.handle_frame(
            p2p.TunnelFrame(type=p2p.TUNNEL_OPEN, stream_id=2, target="phone")
        )
        await _wait_for(lambda: bridge.active_streams == 1)
        await bridge.stop()

    asyncio.run(run())
