package com.devaraj.maya.data.cloud

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class GeminiRepositoryStreamTest {

    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private fun repo(): GeminiRepository =
        GeminiRepository(apiKeyProvider = { "test-key" }, endpoint = server.url("/v1beta").toString())

    private fun sse(body: String): MockResponse = MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "text/event-stream")
        .setBody(body)

    private fun chunk(text: String): String =
        """data: {"candidates":[{"content":{"parts":[{"text":${JsonPrimitive(text)}}]}}]}"""

    private val messages = listOf(
        GeminiRepository.GeminiMessage("user", "epdi irukka"),
        GeminiRepository.GeminiMessage("assistant", "super da"),
        GeminiRepository.GeminiMessage("user", "enna panra"),
    )

    @Test
    fun `streams sse deltas and returns the full reply`() = runBlocking {
        val body = chunk("Vanakkam ") + "\n\n" + chunk("da!") + "\n\ndata: [DONE]\n\n"
        server.enqueue(sse(body))

        val deltas = mutableListOf<String>()
        val reply = repo().chatStream(messages, systemPrompt = "be Maya") { deltas.add(it) }

        assertEquals(listOf("Vanakkam ", "da!"), deltas)
        assertEquals("Vanakkam da!", reply.text)
        assertEquals("gemini-3.5-flash-lite", reply.model)

        val request = server.takeRequest()
        assertEquals(
            "/v1beta/models/gemini-3.5-flash-lite:streamGenerateContent?alt=sse",
            request.path,
        )
        assertEquals("test-key", request.getHeader("x-goog-api-key"))
        val sent = Json.parseToJsonElement(request.body.readUtf8()).jsonObject
        assertTrue(sent.containsKey("systemInstruction"))
        assertEquals(3, sent["contents"]!!.let { it.toString().split("\"role\"").size - 1 })
    }

    @Test
    fun `skips thought parts in the stream`() = runBlocking {
        val body = """data: {"candidates":[{"content":{"parts":[{"text":"secret","thought":true},{"text":"Answer da."}]}}]}""" + "\n\n"
        server.enqueue(sse(body))

        val reply = repo().chatStream(messages) {}

        assertEquals("Answer da.", reply.text)
    }

    @Test
    fun `falls back to the next model when the primary is busy before any text`() = runBlocking {
        val busy = MockResponse().setResponseCode(503).setBody("""{"error":"busy"}""")
        server.enqueue(busy)
        server.enqueue(busy)
        server.enqueue(sse(chunk("Seri da.") + "\n\n"))

        val reply = repo().chatStream(messages) {}

        assertEquals("Seri da.", reply.text)
        assertEquals("gemini-flash-lite-latest", reply.model)
        assertEquals(3, server.requestCount)
        server.takeRequest()
        server.takeRequest()
        val fallback = server.takeRequest()
        assertTrue(fallback.path!!.contains("/models/gemini-flash-lite-latest:streamGenerateContent"))
    }

    @Test
    fun `non retryable error fails without trying another model`() = runBlocking {
        server.enqueue(MockResponse().setResponseCode(400).setBody("""{"error":"bad key"}"""))

        var failed = false
        try {
            repo().chatStream(messages) {}
        } catch (_: Exception) {
            failed = true
        }

        assertTrue(failed)
        assertEquals(1, server.requestCount)
    }

    @Test
    fun `empty stream is treated as an error`() = runBlocking {
        server.enqueue(sse("data: {\"candidates\":[]}\n\n"))

        var failed = false
        try {
            repo().chatStream(messages) {}
        } catch (_: Exception) {
            failed = true
        }

        assertTrue(failed)
    }

    @Test
    fun `parseReplyChunk ignores payloads without candidates`() {
        assertEquals("", repo().parseReplyChunk("""{"promptFeedback":{"blockReason":"SAFETY"}}"""))
        assertEquals(
            "Hello",
            repo().parseReplyChunk("""{"candidates":[{"content":{"parts":[{"text":"Hello"}]}}]}"""),
        )
    }
}
