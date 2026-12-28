package com.devaraj.maya.voice

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SentenceBufferTest {

    @Test
    fun `splits sentences fed in one chunk`() {
        val buffer = SentenceBuffer()
        val out = buffer.append("Hello da. How are you? Fine!")
        assertEquals(listOf("Hello da.", "How are you?"), out)
        assertEquals("Fine!", buffer.flush())
    }

    @Test
    fun `waits for the next chunk when punctuation ends a chunk`() {
        val buffer = SentenceBuffer()
        assertTrue(buffer.append("Ada da.").isEmpty())
        assertEquals(listOf("Ada da."), buffer.append(" Enna aachu"))
        assertEquals("Enna aachu", buffer.flush())
    }

    @Test
    fun `flush returns the trailing text without punctuation`() {
        val buffer = SentenceBuffer()
        val out = buffer.append("seri da")
        assertTrue(out.isEmpty())
        assertEquals("seri da", buffer.flush())
        assertEquals("", buffer.flush())
    }

    @Test
    fun `keeps decimal numbers together`() {
        val buffer = SentenceBuffer()
        val out = buffer.append("It is 3.5 now. Next")
        assertEquals(listOf("It is 3.5 now."), out)
        assertEquals("Next", buffer.flush())
    }

    @Test
    fun `keeps ellipsis and repeated punctuation together`() {
        val buffer = SentenceBuffer()
        val out = buffer.append("Wait... really?! ok")
        assertEquals(listOf("Wait...", "really?!"), out)
        assertEquals("ok", buffer.flush())
    }

    @Test
    fun `splits on newlines and tamil danda`() {
        val buffer = SentenceBuffer()
        val out = buffer.append("line one\nline two\nநன்றி। அடுத்து")
        assertEquals(listOf("line one", "line two", "நன்றி।"), out)
        assertEquals("அடுத்து", buffer.flush())
    }
}
