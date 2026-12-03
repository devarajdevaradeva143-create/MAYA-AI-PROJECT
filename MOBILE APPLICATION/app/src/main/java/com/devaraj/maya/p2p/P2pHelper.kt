package com.devaraj.maya.p2p

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeout
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.security.SecureRandom
import java.util.Base64
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * Optional signaling helper client. Only signed offer/answer strings are exchanged;
 * the helper never sees media, files or tunnel bytes.
 */
object P2pHelper {
    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.SECONDS)
        .build()

    fun randomRoom(): String {
        val bytes = ByteArray(18)
        SecureRandom().nextBytes(bytes)
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes)
    }

    /** Send an offer and wait for the peer's signed answer. */
    suspend fun offer(
        baseUrl: String,
        room: String,
        offer: String,
        timeoutMillis: Long = 120_000L,
    ): String = withTimeout(timeoutMillis) {
        suspendCancellableCoroutine { continuation ->
            val request = Request.Builder().url(wsUrl(baseUrl, room, "offerer")).build()
            val socket = client.newWebSocket(request, object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    webSocket.send(offer)
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    when (frameType(text)) {
                        "signal" -> {
                            if (!continuation.isCompleted) {
                                continuation.resume(framePayload(text))
                            }
                            webSocket.close(1000, null)
                        }
                        "peer_left" -> fail(continuation, "The laptop left the helper room")
                    }
                }

                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) =
                    fail(continuation, t.message ?: "Helper connection failed")

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    fail(continuation, reason.ifBlank { "Helper closed the room" })
                }
            })
            continuation.invokeOnCancellation { socket.cancel() }
        }
    }

    /** Wait for an offer, sign an answer, and send it back. */
    suspend fun answer(
        baseUrl: String,
        room: String,
        makeAnswer: suspend (String) -> String,
        timeoutMillis: Long = 120_000L,
    ): String = withTimeout(timeoutMillis) {
        suspendCancellableCoroutine { continuation ->
            val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
            val answered = AtomicBoolean(false)
            val request = Request.Builder().url(wsUrl(baseUrl, room, "answerer")).build()
            val socket = client.newWebSocket(request, object : WebSocketListener() {
                override fun onMessage(webSocket: WebSocket, text: String) {
                    when (frameType(text)) {
                        "signal" -> {
                            if (!answered.compareAndSet(false, true)) return
                            scope.launch {
                                try {
                                    val answer = makeAnswer(framePayload(text))
                                    webSocket.send(answer)
                                    if (!continuation.isCompleted) {
                                        continuation.resume(answer)
                                    }
                                    webSocket.close(1000, null)
                                } catch (error: Exception) {
                                    fail(continuation, error.message ?: "Answer failed")
                                }
                            }
                        }
                        "peer_left" -> fail(continuation, "The laptop left the helper room")
                    }
                }

                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) =
                    fail(continuation, t.message ?: "Helper connection failed")

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    fail(continuation, reason.ifBlank { "Helper closed the room" })
                }
            })
            continuation.invokeOnCancellation {
                answered.set(true)
                socket.cancel()
            }
        }
    }

    private fun fail(
        continuation: kotlinx.coroutines.CancellableContinuation<String>,
        message: String,
    ) {
        if (!continuation.isCompleted) {
            continuation.resumeWithException(IllegalStateException(message))
        }
    }

    private fun frameType(text: String): String = try {
        JSONObject(text).optString("type")
    } catch (_: Exception) {
        ""
    }

    private fun framePayload(text: String): String = try {
        JSONObject(text).optString("payload")
    } catch (_: Exception) {
        ""
    }

    private fun wsUrl(baseUrl: String, room: String, role: String): String {
        var base = baseUrl.trim().trimEnd('/')
        base = when {
            base.startsWith("https://") -> "wss://" + base.removePrefix("https://")
            base.startsWith("http://") -> "ws://" + base.removePrefix("http://")
            base.startsWith("ws://") || base.startsWith("wss://") -> base
            else -> "wss://$base"
        }
        return "$base/ws/$room?role=$role"
    }
}
