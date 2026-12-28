package com.devaraj.maya.voice

/**
 * Turns a chat-style reply into plain text a TTS engine can read.
 *
 * Markdown and emoji are visual only; spoken aloud they turn into
 * "star star" / "hash" noise, so they are removed before speaking.
 */
object SpeechText {

    fun strip(text: String): String {
        var s = text
        s = s.replace(Regex("```[\\s\\S]*?```"), " ")
        s = s.replace(Regex("`([^`]*)`"), "$1")
        s = s.replace(Regex("!\\[[^\\]]*]\\([^)]*\\)"), " ")
        s = s.replace(Regex("\\[([^\\]]*)]\\([^)]*\\)"), "$1")
        s = s.replace(Regex("(?m)^\\s{0,3}#{1,6}\\s*"), "")
        s = s.replace(Regex("(?m)^\\s*[-*+]\\s+"), "")
        s = s.replace(Regex("(?m)^\\s*\\d+[.)]\\s+"), "")
        s = s.replace(Regex("~~(.*?)~~"), "$1")
        s = s.replace(Regex("(\\*\\*|__)(.*?)\\1"), "$2")
        s = s.replace(Regex("(\\*|_)(.*?)\\1"), "$2")
        s = s.replace(Regex("<[^>]+>"), " ")
        s = removeEmoji(s)
        s = s.replace(Regex("[ \\t]+"), " ")
        s = s.replace(Regex("\\n{2,}"), "\n")
        return s.trim()
    }

    private fun removeEmoji(input: String): String {
        val out = StringBuilder(input.length)
        var i = 0
        while (i < input.length) {
            val codePoint = input.codePointAt(i)
            if (!isEmoji(codePoint)) out.appendCodePoint(codePoint)
            i += Character.charCount(codePoint)
        }
        return out.toString()
    }

    private fun isEmoji(codePoint: Int): Boolean =
        codePoint in 0x1F000..0x1FAFF ||   // emoji blocks (includes ❤️'s companions)
            codePoint in 0x2600..0x27BF || // misc symbols / dingbats
            codePoint in 0x2190..0x21FF || // arrows
            codePoint in 0x2B00..0x2BFF || // stars, arrows
            codePoint == 0xFE0F ||          // variation selector-16
            codePoint == 0x200D ||          // zero-width joiner
            codePoint == 0x2764            // heavy black heart
}

/**
 * Splits streamed reply text into speakable sentences.
 *
 * Feed every streamed delta to [append]; it returns any sentences that became
 * complete. Call [flush] once the stream ends to get the trailing text.
 * Punctuation at the very end of the current buffer waits for the next chunk
 * so decimals ("3.5") and ellipses ("wait...") are not split mid-way.
 */
class SentenceBuffer {

    private val pending = StringBuilder()

    fun append(delta: String): List<String> {
        if (delta.isEmpty()) return emptyList()
        pending.append(delta)
        val sentences = ArrayList<String>()
        while (true) {
            val end = findBoundary() ?: break
            val sentence = pending.substring(0, end).trim()
            pending.delete(0, end)
            if (sentence.isNotEmpty()) sentences.add(sentence)
        }
        return sentences
    }

    fun flush(): String {
        val rest = pending.toString().trim()
        pending.setLength(0)
        return rest
    }

    private fun findBoundary(): Int? {
        for (i in 0 until pending.length) {
            val c = pending[i]
            val newline = c == '\n'
            val punct = c == '.' || c == '!' || c == '?' || c == '।'
            if (!newline && !punct) continue
            // Wait for the next character before deciding: the chunk may have
            // ended right after a decimal point or the first dot of "...".
            if (i + 1 >= pending.length) return null
            if (punct) {
                val next = pending[i + 1]
                // Decimal number like 3.5
                if (c == '.' && (next.isDigit() || (i > 0 && pending[i - 1].isDigit()))) continue
                // Keep repeated punctuation (..., !!, ?!) together.
                if (next == '.' || next == '!' || next == '?' || next == '।') continue
            }
            return i + 1
        }
        return null
    }
}
