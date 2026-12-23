package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol

internal class JsonCursor(
    private val text: String,
) {
    private var position = 0

    val isAtEnd: Boolean get() = position >= text.length

    fun peek(): Char {
        checkProtocol(!isAtEnd, ProtocolFailure.PROTOCOL_VIOLATION)
        return text[position]
    }

    fun next(): Char = peek().also { position++ }

    fun consume(expected: Char): Boolean {
        val isExpected = !isAtEnd && text[position] == expected
        if (isExpected) {
            position++
        }
        return isExpected
    }

    fun expect(expected: Char) {
        checkProtocol(consume(expected), ProtocolFailure.PROTOCOL_VIOLATION)
    }

    fun skipWhitespace() {
        while (!isAtEnd && text[position] in WHITESPACE_CHARACTERS) {
            position++
        }
    }

    private companion object {
        const val WHITESPACE_CHARACTERS = " \t\n\r"
    }
}
