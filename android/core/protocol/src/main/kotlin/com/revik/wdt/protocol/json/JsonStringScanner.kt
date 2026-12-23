package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol

internal class JsonStringScanner(
    private val cursor: JsonCursor,
) {
    fun scan(): String {
        cursor.expect('"')
        val text = StringBuilder()
        var character = cursor.next()
        while (character != '"') {
            checkProtocol(character >= ' ', ProtocolFailure.PROTOCOL_VIOLATION)
            text.append(if (character == '\\') scanEscape() else character)
            character = cursor.next()
        }
        return text.toString()
    }

    private fun scanEscape(): Char {
        val escaped = cursor.next()
        if (escaped == 'u') {
            return scanCodeUnit()
        }
        return escapedCharacters[escaped] ?: throw ProtocolException(ProtocolFailure.PROTOCOL_VIOLATION)
    }

    private fun scanCodeUnit(): Char {
        var codeUnit = 0
        repeat(CODE_UNIT_DIGITS) {
            val digit = HEXADECIMAL_DIGITS.indexOf(cursor.next().lowercaseChar())
            checkProtocol(digit >= 0, ProtocolFailure.PROTOCOL_VIOLATION)
            codeUnit = codeUnit * HEXADECIMAL_DIGITS.length + digit
        }
        return codeUnit.toChar()
    }

    private companion object {
        const val HEXADECIMAL_DIGITS = "0123456789abcdef"
        const val CODE_UNIT_DIGITS = 4
        val escapedCharacters =
            mapOf(
                '"' to '"',
                '\\' to '\\',
                '/' to '/',
                'b' to '\b',
                'f' to '\u000C',
                'n' to '\n',
                'r' to '\r',
                't' to '\t',
            )
    }
}
