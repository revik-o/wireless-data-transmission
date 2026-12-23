package com.revik.wdt.conformance.json

class JsonStringReader(
    private val source: JsonCharacterSource,
) {
    fun read(): String {
        source.expect('"')
        val text = StringBuilder()
        var character = source.next()
        while (character != '"') {
            when {
                character == '\\' -> text.append(readEscape())
                character < FIRST_UNESCAPED_CHARACTER -> source.fail("control character in a string")
                else -> text.append(character)
            }
            character = source.next()
        }
        return text.toString()
    }

    private fun readEscape(): Char =
        when (val escaped = source.next()) {
            '"', '\\', '/' -> escaped
            'b' -> '\b'
            'f' -> '\u000C'
            'n' -> '\n'
            'r' -> '\r'
            't' -> '\t'
            'u' -> readUnicodeEscape()
            else -> source.fail("invalid escape '\\$escaped'")
        }

    private fun readUnicodeEscape(): Char {
        var codeUnit = 0
        repeat(UNICODE_ESCAPE_DIGIT_COUNT) {
            val digit = Character.digit(source.next(), HEXADECIMAL_RADIX)
            if (digit < 0) {
                source.fail("invalid unicode escape")
            }
            codeUnit = codeUnit * HEXADECIMAL_RADIX + digit
        }
        return codeUnit.toChar()
    }

    private companion object {
        const val FIRST_UNESCAPED_CHARACTER = ' '
        const val UNICODE_ESCAPE_DIGIT_COUNT = 4
        const val HEXADECIMAL_RADIX = 16
    }
}
