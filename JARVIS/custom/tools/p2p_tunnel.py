"""Loopback TCP bridge carried over the P2P ``tunnel`` data channel.

One side runs a listener on ``127.0.0.1`` that forwards every accepted socket
to a *fixed* allowlisted service on the peer. The peer accepts ``OPEN`` frames
only for names in its own allowlist, so a stream can never reach an arbitrary
host or port.

Both ends use the same class:

* ``start()`` binds the loopback listener (only when ``remote_target`` is set).
* ``handle_binary()`` is the synchronous entry point for tunnel frames arriving
  from :class:`custom.tools.p2p.P2PSession`.
* ``stop()`` closes every stream and the listener.

Nothing here binds a public interface, dials a remote host, or stores payloads.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from custom.tools.p2p import (
    P2PError,
    TUNNEL_CHANNEL,
    TUNNEL_MAX_PAYLOAD,
    TunnelFrame,
    decode_tunnel_frame,
    encode_tunnel_close,
    encode_tunnel_data,
    encode_tunnel_open,
    encode_tunnel_reset,
    tunnel_stream_ids,
)

logger = logging.getLogger("maya.p2p.tunnel")

TUNNEL_BIND = "127.0.0.1"
TUNNEL_PORT = 18421

# Receiver-side allowlist. A name maps to exactly one loopback service.
TUNNEL_TARGETS: dict[str, tuple[str, int]] = {
    "api": ("127.0.0.1", 8420),
    "phone": ("127.0.0.1", 8421),
}

TUNNEL_MAX_STREAMS = 8
TUNNEL_CHUNK_BYTES = TUNNEL_MAX_PAYLOAD
TUNNEL_BUFFER_HIGH = 512 * 1024
TUNNEL_BUFFER_LOW = 64 * 1024
TUNNEL_IDLE_SECONDS = 180.0
TUNNEL_WRITE_STALL_SECONDS = 30.0
TUNNEL_CONNECT_SECONDS = 10.0
TUNNEL_REAP_INTERVAL = 5.0

ConnectFactory = Callable[[str, int], Awaitable[tuple[Any, Any]]]
EventCallback = Callable[[str, dict[str, Any]], None]


@dataclass
class _Stream:
    stream_id: int
    target: str
    reader: Any
    writer: Any
    task: asyncio.Task | None = None
    last_active: float = field(default_factory=time.monotonic)


class TunnelBridge:
    """Pumps bytes between loopback sockets and the WebRTC tunnel channel."""

    def __init__(
        self,
        session: Any,
        *,
        targets: dict[str, tuple[str, int]] | None = None,
        bind: str = TUNNEL_BIND,
        port: int = TUNNEL_PORT,
        remote_target: str | None = None,
        offerer: bool = True,
        max_streams: int = TUNNEL_MAX_STREAMS,
        chunk_size: int = TUNNEL_CHUNK_BYTES,
        buffer_high: int = TUNNEL_BUFFER_HIGH,
        buffer_low: int = TUNNEL_BUFFER_LOW,
        idle_timeout: float = TUNNEL_IDLE_SECONDS,
        stall_timeout: float = TUNNEL_WRITE_STALL_SECONDS,
        connect: ConnectFactory | None = None,
        on_event: EventCallback | None = None,
    ) -> None:
        self.session = session
        self.targets = dict(TUNNEL_TARGETS if targets is None else targets)
        self.bind = bind
        self.port = int(port)
        self.remote_target = str(remote_target or "")
        self.offerer = bool(offerer)
        self.max_streams = max(1, int(max_streams))
        self.chunk_size = max(1, min(int(chunk_size), TUNNEL_MAX_PAYLOAD))
        self.buffer_high = max(0, int(buffer_high))
        self.buffer_low = max(0, min(int(buffer_low), self.buffer_high))
        self.idle_timeout = max(1.0, float(idle_timeout))
        self.stall_timeout = max(0.0, float(stall_timeout))
        self.on_event = on_event
        self._connect = connect or asyncio.open_connection

        self._streams: dict[int, _Stream] = {}
        self._ids = tunnel_stream_ids(self.offerer)
        self._tasks: set[asyncio.Task] = set()
        self._server: Any | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._reaper: asyncio.Task | None = None
        self._closing = False

    # -- state ---------------------------------------------------------

    @property
    def active_streams(self) -> int:
        return len(self._streams)

    @property
    def bound_port(self) -> int:
        if self._server is None:
            return 0
        for socket in getattr(self._server, "sockets", None) or ():
            address = socket.getsockname()
            if address:
                return int(address[1])
        return 0

    @property
    def listening(self) -> bool:
        return bool(self._server is not None and getattr(self._server, "is_serving", lambda: True)())

    def _emit(self, kind: str, **details: Any) -> None:
        if self.on_event is None:
            return
        try:
            self.on_event(kind, dict(details))
        except Exception:  # pragma: no cover - UI callbacks must never break the bridge
            logger.debug("tunnel event callback failed", exc_info=True)

    # -- lifecycle -----------------------------------------------------

    async def start(self, remote_target: str | None = None) -> int:
        """Bind the loopback listener. Returns the bound port."""
        if remote_target is not None:
            self.remote_target = str(remote_target)
        if not self.remote_target:
            raise P2PError("tunnel_target_missing", "No tunnel target was configured")
        if self.remote_target not in self.targets:
            raise P2PError("tunnel_target_unknown", "Tunnel target is not allowlisted")
        if self._server is not None:
            return self.bound_port
        self._loop = asyncio.get_running_loop()
        self._closing = False
        self._server = await asyncio.start_server(self._on_local_client, self.bind, self.port)
        self._reaper = self._spawn(self._reap_idle())
        self._emit("listening", port=self.bound_port, target=self.remote_target)
        return self.bound_port

    async def stop(self) -> None:
        """Close the listener and every stream."""
        self._closing = True
        server, self._server = self._server, None
        if server is not None:
            server.close()
            with contextlib.suppress(Exception):
                await server.wait_closed()
        for task in list(self._tasks):
            task.cancel()
        self._tasks.clear()
        self._reaper = None
        for stream in list(self._streams.values()):
            self._streams.pop(stream.stream_id, None)
            self._close_writer(stream)
        self._emit("stopped")

    def abort(self, reason: str = "channel_closed") -> None:
        """Drop every stream without sending frames (channel is already gone)."""
        self._closing = True
        for task in list(self._tasks):
            task.cancel()
        self._tasks.clear()
        for stream in list(self._streams.values()):
            self._streams.pop(stream.stream_id, None)
            self._close_writer(stream)
        self._emit("aborted", reason=reason)

    # -- frame entry points -------------------------------------------

    def handle_binary(self, data: bytes) -> None:
        """Synchronous entry point for ``P2PSession.on_binary``."""
        frame = decode_tunnel_frame(data)
        self._spawn(self.handle_frame(frame))

    async def handle_frame(self, frame: TunnelFrame) -> None:
        if self._closing:
            return
        if frame.kind == "open":
            await self._open_remote(frame)
        elif frame.kind == "data":
            await self._write_local(frame)
        elif frame.kind == "close":
            await self._close_incoming(frame.stream_id)
        else:
            self._drop_stream(frame.stream_id)

    # -- listener side -------------------------------------------------

    async def _on_local_client(self, reader: Any, writer: Any) -> None:
        if self._closing:
            self._close_writer_obj(writer)
            return
        if len(self._streams) >= self.max_streams:
            self._emit("refused", reason="busy")
            self._close_writer_obj(writer)
            return
        stream_id = next(self._ids, 0)
        if not stream_id:
            self._emit("refused", reason="no_stream_id")
            self._close_writer_obj(writer)
            return
        try:
            self.session.send_raw(
                TUNNEL_CHANNEL, encode_tunnel_open(stream_id, self.remote_target)
            )
        except Exception as exc:  # noqa: BLE001 - channel closed or refused
            self._emit("refused", reason=str(exc))
            self._close_writer_obj(writer)
            return
        stream = _Stream(
            stream_id=stream_id,
            target=self.remote_target,
            reader=reader,
            writer=writer,
        )
        self._streams[stream_id] = stream
        stream.task = self._spawn(self._pump(stream))
        self._emit("open", stream_id=stream_id, direction="out")

    # -- receiver side -------------------------------------------------

    async def _open_remote(self, frame: TunnelFrame) -> None:
        if frame.stream_id in self._streams:
            self._send(encode_tunnel_reset(frame.stream_id, "duplicate_stream"))
            return
        if len(self._streams) >= self.max_streams:
            self._send(encode_tunnel_reset(frame.stream_id, "busy"))
            return
        address = self.targets.get(frame.target)
        if address is None:
            self._send(encode_tunnel_reset(frame.stream_id, "refused"))
            self._emit("refused", stream_id=frame.stream_id, target=frame.target)
            return
        host, port = address
        try:
            reader, writer = await asyncio.wait_for(
                self._connect(host, int(port)), timeout=TUNNEL_CONNECT_SECONDS
            )
        except Exception as exc:  # noqa: BLE001 - timeouts and refused sockets
            self._send(encode_tunnel_reset(frame.stream_id, "connect_failed"))
            self._emit("refused", stream_id=frame.stream_id, target=frame.target, error=str(exc))
            return
        stream = _Stream(
            stream_id=frame.stream_id,
            target=frame.target,
            reader=reader,
            writer=writer,
        )
        self._streams[frame.stream_id] = stream
        stream.task = self._spawn(self._pump(stream))
        self._emit("open", stream_id=frame.stream_id, direction="in", target=frame.target)

    async def _write_local(self, frame: TunnelFrame) -> None:
        stream = self._streams.get(frame.stream_id)
        if stream is None:
            self._send(encode_tunnel_reset(frame.stream_id, "unknown_stream"))
            return
        try:
            stream.writer.write(frame.data)
            await stream.writer.drain()
        except Exception:  # noqa: BLE001 - a dead socket ends only its own stream
            await self._reset_stream(stream, "write_failed")
            return
        stream.last_active = time.monotonic()

    async def _close_incoming(self, stream_id: int) -> None:
        stream = self._streams.get(stream_id)
        if stream is None:
            return
        await self._finish(stream, notify=False)

    # -- pumping -------------------------------------------------------

    async def _pump(self, stream: _Stream) -> None:
        """Ship socket bytes to the peer. EOF becomes CLOSE, errors RESET."""
        try:
            while not self._closing:
                chunk = await stream.reader.read(self.chunk_size)
                if not chunk:
                    await self._finish(stream, notify=True)
                    return
                await self._wait_writable()
                self._send(encode_tunnel_data(stream.stream_id, chunk))
                stream.last_active = time.monotonic()
        except asyncio.CancelledError:
            raise
        except P2PError:
            await self._reset_stream(stream, "stalled")
        except Exception:  # noqa: BLE001 - socket read failure
            await self._reset_stream(stream, "read_failed")

    async def _wait_writable(self) -> None:
        """Apply channel backpressure before queueing another chunk."""
        deadline = time.monotonic() + self.stall_timeout
        while self._buffered() > self.buffer_high:
            if time.monotonic() >= deadline:
                raise P2PError("tunnel_stalled", "Tunnel channel is not draining")
            await asyncio.sleep(0.01)

    def _buffered(self) -> int:
        try:
            return int(self.session.buffered_amount(TUNNEL_CHANNEL) or 0)
        except Exception:  # noqa: BLE001 - unknown backends report nothing
            return 0

    # -- cleanup -------------------------------------------------------

    async def _reset_stream(self, stream: _Stream, reason: str) -> None:
        self._send(encode_tunnel_reset(stream.stream_id, reason))
        await self._finish(stream, notify=False)
        self._emit("reset", stream_id=stream.stream_id, reason=reason)

    async def _finish(self, stream: _Stream, *, notify: bool) -> None:
        if notify:
            with contextlib.suppress(Exception):
                self._send(encode_tunnel_close(stream.stream_id))
        self._streams.pop(stream.stream_id, None)
        if stream.task is not None and stream.task is not asyncio.current_task():
            stream.task.cancel()
        self._close_writer(stream)
        self._emit("close", stream_id=stream.stream_id)

    def _drop_stream(self, stream_id: int) -> None:
        stream = self._streams.pop(stream_id, None)
        if stream is None:
            return
        if stream.task is not None:
            stream.task.cancel()
        self._close_writer(stream)
        self._emit("reset", stream_id=stream_id)

    def _close_writer(self, stream: _Stream) -> None:
        self._close_writer_obj(stream.writer)

    @staticmethod
    def _close_writer_obj(writer: Any) -> None:
        with contextlib.suppress(Exception):
            if writer.can_write_eof():
                writer.write_eof()
        with contextlib.suppress(Exception):
            writer.close()

    async def _reap_idle(self) -> None:
        interval = max(0.05, min(TUNNEL_REAP_INTERVAL, self.idle_timeout / 2))
        try:
            while not self._closing:
                await asyncio.sleep(interval)
                now = time.monotonic()
                for stream in list(self._streams.values()):
                    if now - stream.last_active > self.idle_timeout:
                        await self._reset_stream(stream, "idle")
        except asyncio.CancelledError:
            raise

    # -- helpers -------------------------------------------------------

    def _send(self, frame: bytes) -> None:
        try:
            self.session.send_raw(TUNNEL_CHANNEL, frame)
        except Exception:  # noqa: BLE001 - nothing to do once the channel is closed
            self._emit("send_failed")

    def _spawn(self, coro: Any) -> asyncio.Task:
        loop = self._loop
        if loop is None:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError as exc:
                raise P2PError("no_loop", "Tunnel bridge has no event loop") from exc
        task = loop.create_task(coro)
        self._tasks.add(task)

        def _done(finished: asyncio.Task) -> None:
            self._tasks.discard(finished)
            if not finished.cancelled():
                with contextlib.suppress(Exception):
                    finished.exception()

        task.add_done_callback(_done)
        return task


__all__ = [
    "TunnelBridge",
    "TUNNEL_BIND",
    "TUNNEL_PORT",
    "TUNNEL_TARGETS",
    "TUNNEL_MAX_STREAMS",
]
