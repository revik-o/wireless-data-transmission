package com.revik.wdt.conformance.json

class JsonNumberReader(
    private val source: JsonCharacterSource,
) {
    fun read(): String {
        val text = StringBuilder()
        appendIf(text) { character -> character == '-' }
        if (!appendIf(text) { character -> character == '0' }) {
            appendDigits(text)
        }
        if (appendIf(text) { character -> character == '.' }) {
            appendDigits(text)
        }
        if (appendIf(text) { character -> character == 'e' || character == 'E' }) {
            appendIf(text) { character -> character == '+' || character == '-' }
            appendDigits(text)
        }
        return text.toString()
    }

    private fun appendIf(
        text: StringBuilder,
        predicate: (Char) -> Boolean,
    ): Boolean {
        val matches = source.peekMatches(predicate)
        if (matches) {
            text.append(source.next())
        }
        return matches
    }

    private fun appendDigits(text: StringBuilder) {
        if (!appendIf(text, ::isDigit)) {
            source.fail("expected a digit")
        }
        while (appendIf(text, ::isDigit)) {
            continue
        }
    }

    private fun isDigit(character: Char): Boolean = character in '0'..'9'
}
