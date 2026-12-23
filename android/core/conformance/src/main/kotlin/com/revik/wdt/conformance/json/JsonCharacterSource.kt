package com.revik.wdt.conformance.json

import java.io.Reader

class JsonCharacterSource(
    private val reader: Reader,
) {
    private var peekedCharacter: Int = reader.read()
    private var offset: Long = 0

    val isAtEnd: Boolean get() = peekedCharacter == END_OF_INPUT

    fun peek(): Char = if (isAtEnd) fail("unexpected end of input") else peekedCharacter.toChar()

    fun peekMatches(predicate: (Char) -> Boolean): Boolean = !isAtEnd && predicate(peekedCharacter.toChar())

    fun next(): Char {
        val character = peek()
        peekedCharacter = reader.read()
        offset++
        return character
    }

    fun expect(expected: Char) {
        val actual = next()
        if (actual != expected) {
            fail("expected '$expected' but found '$actual'")
        }
    }

    fun skipWhitespace() {
        while (peekMatches { character -> character in WHITESPACE_CHARACTERS }) {
            next()
        }
    }

    fun fail(message: String): Nothing = throw VectorFormatException("$message at character $offset")

    private companion object {
        const val END_OF_INPUT = -1
        const val WHITESPACE_CHARACTERS = " \t\n\r"
    }
}
