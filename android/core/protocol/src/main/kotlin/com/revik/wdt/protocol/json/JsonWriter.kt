package com.revik.wdt.protocol.json

internal object JsonWriter {
    private const val HEXADECIMAL_RADIX = 16
    private const val CODE_UNIT_DIGITS = 4
    private val shortEscapes =
        mapOf(
            '"' to '"',
            '\\' to '\\',
            '\b' to 'b',
            '\u000C' to 'f',
            '\n' to 'n',
            '\r' to 'r',
            '\t' to 't',
        )

    fun write(document: JsonValue.JsonObject): ByteArray =
        StringBuilder()
            .also { output -> appendValue(output, document) }
            .toString()
            .toByteArray(Charsets.UTF_8)

    private fun appendValue(
        output: StringBuilder,
        value: JsonValue,
    ) {
        when (value) {
            is JsonValue.JsonObject -> appendObject(output, value)
            is JsonValue.JsonArray -> appendArray(output, value)
            is JsonValue.JsonText -> appendText(output, value.text)
            is JsonValue.JsonInteger -> output.append(value.number)
            is JsonValue.JsonBoolean -> output.append(value.isTrue)
            JsonValue.JsonForbidden -> output.append("null")
        }
    }

    private fun appendObject(
        output: StringBuilder,
        value: JsonValue.JsonObject,
    ) {
        output.append('{')
        value.members.entries.forEachIndexed { position, (name, member) ->
            if (position > 0) {
                output.append(',')
            }
            appendText(output, name)
            output.append(':')
            appendValue(output, member)
        }
        output.append('}')
    }

    private fun appendArray(
        output: StringBuilder,
        value: JsonValue.JsonArray,
    ) {
        output.append('[')
        value.elements.forEachIndexed { position, element ->
            if (position > 0) {
                output.append(',')
            }
            appendValue(output, element)
        }
        output.append(']')
    }

    private fun appendText(
        output: StringBuilder,
        text: String,
    ) {
        output.append('"')
        text.forEachIndexed { index, character ->
            val shortEscape = shortEscapes[character]
            when {
                shortEscape != null -> {
                    output.append('\\').append(shortEscape)
                }

                character < ' ' || Utf8Text.isUnpairedSurrogate(text, index) -> {
                    val codeUnit = character.code.toString(HEXADECIMAL_RADIX)
                    output.append("\\u").append(codeUnit.padStart(CODE_UNIT_DIGITS, '0'))
                }

                else -> {
                    output.append(character)
                }
            }
        }
        output.append('"')
    }
}
