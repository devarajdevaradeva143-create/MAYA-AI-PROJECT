package com.devaraj.maya.p2p

import android.util.Log
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.nio.ByteBuffer
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Loopback TCP bridge carried over the WebRTC `tunnel` data channel.
 *
 * One side listens on a loopback port and forwards each accepted socket to a fixed,
 * allowlisted service on the peer. The peer accepts OPEN frames only for its own allowlist,
 * so a stream can never reach an arbitrary host or port.
 *
 * The phone side listens on `127.0.0.1:18420` and forwards to the laptop API (`api`);
 * the laptop side listens on `127.0.0.1:18421` and forwards to the phone server (`phone`).
 *
 * Frame layout matches the Python core exactly:
 * `type(1) | streamId(4, big endian) | length(4, big endian) | payload`.
 *
 * Nothing here binds a public interface or stores payload bytes.
 */
class TunnelBridge(
    private val send: (String, ByteArray) -> Unit,
    private val buffered: (String) -> Long,
    private val remoteTarget: String = DEFAULT_REMOTE_TARGET,
    private val bindPort: Int = DEFAULT_PORT,
    private val targets: Map<String, InetSocketAddress> = DEFAULT_TARGETS,
    private val maxStreams: Int = MAX_STREAMS,
    private val chunkBytes: Int = MAX_PAYLOAD,
    private val idleMillis: Long = IDLE_MILLIS,
) {
    private class Stream(val id: Int, val socket: Socket, val target: String) {
        @Volatile var lastActive: Long = System.currentTimeMillis()
        var pump: Thread? = null
    }

    private val lock = Any()
    private val streams = HashMap<Int, Stream>()
    private val closed = AtomicBoolean(true)
    private var server: ServerSocket? = null
    private var acceptor: Thread? = null
    private var reaper: Thread? = null
    private var nextId = 2

    /** Align stream ids with the offerer role before [start] (odd offerer / even answerer). */
    @Synchronized
    fun setOfferer(offerer: Boolean) {
        if (streams.isNotEmpty()) return
        nextId = if (offerer) 1 else 2
    }

    val activeStreams: Int
        get() = synchronized(lock) { streams.size }

    val port: Int
        get() = server?.localPort ?: 0

    val isListening: Boolean
        get() = server != null

    /** Bind the loopback listener. Returns the bound port. */
    @Synchronized
    fun start(): Int {
        server?.let { return it.localPort }
        if (remoteTarget !in targets) {
            throw IllegalArgumentException("Tunnel target is not allowlisted")
        }
        val socket = ServerSocket()
        socket.reuseAddress = true
        socket.bind(InetSocketAddress(BIND_HOST, bindPort))
        server = socket
        closed.set(false)

        acceptor = Thread({ acceptLoop(socket) }, "maya-p2p-tunnel-accept").apply {
            isDaemon = true
            start()
        }
        reaper = Thread({ reapLoop() }, "maya-p2p-tunnel-reap").apply {
            isDaemon = true
            start()
        }
        return socket.localPort
    }

    /** Close the listener and every stream. Safe to call more than once. */
    @Synchronized
    fun stop() {
        closed.set(true)
        val socket = server
        server = null
        runCatching { socket?.close() }
        acceptor?.interrupt()
        reaper?.interrupt()
        acceptor = null
        reaper = null
        val open = synchronized(lock) {
            val copy = streams.values.toList()
            streams.clear()
            copy
        }
        open.forEach { closeQuietly(it.socket) }
    }

    /** Entry point for `P2pManager.onBinary` (tunnel channel only). */
    fun onBinary(data: ByteArray) {
        val parsed = parseFrame(data) ?: return
        val (type, streamId, payload) = parsed
        when (type) {
            TYPE_OPEN -> acceptRemote(streamId, String(payload, Charsets.UTF_8))
            TYPE_DATA -> writeRemote(streamId, payload)
            TYPE_CLOSE -> dropStream(streamId)
            TYPE_RESET -> {
                dropStream(streamId)
                Log.d(TAG, "peer reset stream $streamId")
            }
        }
    }

    // -- listener -----------------------------------------------------

    private fun acceptLoop(socket: ServerSocket) {
        while (!closed.get() && !socket.isClosed) {
            val client = try {
                socket.accept()
            } catch (error: Exception) {
                if (!closed.get()) Log.w(TAG, "accept failed: ${error.message}")
                break
            }
            if (activeStreams >= maxStreams) {
                closeQuietly(client)
                continue
            }
            val streamId = nextStreamId()
            val opened = streamId != null && runCatching {
                client.tcpNoDelay = true
                send(TUNNEL_CHANNEL, frame(TYPE_OPEN, streamId, remoteTarget.toByteArray(Charsets.UTF_8)))
            }.isSuccess
            if (!opened) {
                closeQuietly(client)
                continue
            }
            val stream = Stream(streamId!!, client, remoteTarget)
            synchronized(lock) { streams[streamId] = stream }
            pump(stream)
        }
    }

    // -- receiver -----------------------------------------------------

    private fun acceptRemote(streamId: Int, target: String) {
        if (synchronized(lock) { streams.containsKey(streamId) }) {
            sendReset(streamId, "duplicate_stream")
            return
        }
        if (activeStreams >= maxStreams) {
            sendReset(streamId, "busy")
            return
        }
        val address = targets[target]
        if (address == null) {
            sendReset(streamId, "refused")
            return
        }
        val socket = try {
            Socket().apply {
                connect(address, CONNECT_TIMEOUT_MS)
                tcpNoDelay = true
            }
        } catch (error: Exception) {
            sendReset(streamId, "connect_failed")
            return
        }
        val stream = Stream(streamId, socket, target)
        synchronized(lock) { streams[streamId] = stream }
        pump(stream)
    }

    private fun writeRemote(streamId: Int, payload: ByteArray) {
        val stream = synchronized(lock) { streams[streamId] }
        if (stream == null) {
            sendReset(streamId, "unknown_stream")
            return
        }
        try {
            val output = stream.socket.getOutputStream()
            output.write(payload)
            output.flush()
            stream.lastActive = System.currentTimeMillis()
        } catch (error: Exception) {
            resetStream(stream, "write_failed")
        }
    }

    // -- pumping ------------------------------------------------------

    /** Ship socket bytes to the peer. EOF becomes CLOSE, failures become RESET. */
    private fun pump(stream: Stream) {
        val thread = Thread({
            var failure: String? = null
            try {
                val input = stream.socket.getInputStream()
                val buffer = ByteArray(chunkBytes)
                while (!closed.get()) {
                    val read = input.read(buffer)
                    if (read < 0) break
                    if (read == 0) continue
                    if (!awaitWritable()) {
                        failure = "stalled"
                        break
                    }
                    send(TUNNEL_CHANNEL, frame(TYPE_DATA, stream.id, buffer.copyOf(read)))
                    stream.lastActive = System.currentTimeMillis()
                }
            } catch (error: Exception) {
                failure = "read_failed"
            }
            if (failure != null) {
                runCatching { sendResetQuiet(stream.id, failure!!) }
            } else {
                runCatching { send(TUNNEL_CHANNEL, frame(TYPE_CLOSE, stream.id, EMPTY)) }
            }
            dropStream(stream.id)
        }, "maya-p2p-tunnel-${stream.id}")
        thread.isDaemon = true
        stream.pump = thread
        thread.start()
    }

    /** Apply channel backpressure before queueing another chunk. */
    private fun awaitWritable(): Boolean {
        val deadline = System.currentTimeMillis() + STALL_MILLIS
        while (buffered(TUNNEL_CHANNEL) > BUFFER_HIGH) {
            if (System.currentTimeMillis() >= deadline) return false
            try {
                Thread.sleep(POLL_MILLIS)
            } catch (interrupted: InterruptedException) {
                Thread.currentThread().interrupt()
                return false
            }
        }
        return true
    }

    private fun reapLoop() {
        while (!closed.get()) {
            try {
                Thread.sleep(REAP_MILLIS)
            } catch (interrupted: InterruptedException) {
                Thread.currentThread().interrupt()
                return
            }
            val now = System.currentTimeMillis()
            val idle = synchronized(lock) {
                streams.values.filter { now - it.lastActive > idleMillis }
            }
            idle.forEach { resetStream(it, "idle") }
        }
    }

    // -- cleanup ------------------------------------------------------

    private fun resetStream(stream: Stream, reason: String) {
        sendResetQuiet(stream.id, reason)
        dropStream(stream.id)
    }

    private fun sendReset(streamId: Int, reason: String) {
        sendResetQuiet(streamId, reason)
    }

    private fun sendResetQuiet(streamId: Int, reason: String) {
        runCatching {
            send(TUNNEL_CHANNEL, frame(TYPE_RESET, streamId, reason.toByteArray(Charsets.UTF_8)))
        }
    }

    private fun dropStream(streamId: Int) {
        val stream = synchronized(lock) { streams.remove(streamId) } ?: return
        stream.pump?.let { pumpThread ->
            if (pumpThread !== Thread.currentThread()) pumpThread.interrupt()
        }
        closeQuietly(stream.socket)
    }

    private fun nextStreamId(): Int? = synchronized(lock) {
        if (nextId > MAX_STREAM_ID) return null
        val id = nextId
        nextId += 2 // one parity space per side; never collides with the peer
        id
    }

    private fun closeQuietly(socket: Socket?) {
        runCatching { socket?.close() }
    }

    companion object {
        const val TUNNEL_CHANNEL = "tunnel"
        const val DEFAULT_PORT = 18420
        const val DEFAULT_REMOTE_TARGET = "api"

        private const val TAG = "MayaP2pTunnel"
        private const val BIND_HOST = "127.0.0.1"
        private const val TYPE_OPEN = 1
        private const val TYPE_DATA = 2
        private const val TYPE_CLOSE = 3
        private const val TYPE_RESET = 4
        private const val MAX_PAYLOAD = 64 * 1024
        private const val MAX_STREAM_ID = 0x7FFFFFFF
        private const val MAX_STREAMS = 8
        private const val BUFFER_HIGH = 512L * 1024L
        private const val CONNECT_TIMEOUT_MS = 10_000
        private const val STALL_MILLIS = 30_000L
        private const val POLL_MILLIS = 10L
        private const val REAP_MILLIS = 1_000L
        private const val IDLE_MILLIS = 180_000L
        private val EMPTY = ByteArray(0)

        /** Receiver-side allowlist: name to loopback service. */
        val DEFAULT_TARGETS: Map<String, InetSocketAddress> = mapOf(
            "api" to InetSocketAddress("127.0.0.1", 8420),
            "phone" to InetSocketAddress("127.0.0.1", 8421),
        )

        private fun frame(type: Int, streamId: Int, payload: ByteArray): ByteArray =
            ByteBuffer.allocate(9 + payload.size)
                .put(type.toByte())
                .putInt(streamId)
                .putInt(payload.size)
                .put(payload)
                .array()

        private fun parseFrame(data: ByteArray): Triple<Int, Int, ByteArray>? {
            if (data.size < 9) return null
            val buffer = ByteBuffer.wrap(data)
            val type = buffer.get().toInt() and 0xff
            val streamId = buffer.int
            val length = buffer.int
            if (type !in TYPE_OPEN..TYPE_RESET) return null
            if (streamId < 1) return null
            if (length < 0 || length > MAX_PAYLOAD) return null
            if (data.size != 9 + length) return null
            val payload = ByteArray(length)
            buffer.get(payload)
            return Triple(type, streamId, payload)
        }
    }
}
