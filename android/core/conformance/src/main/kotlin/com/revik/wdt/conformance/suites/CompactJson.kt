package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonArray
import com.revik.wdt.conformance.json.JsonBoolean
import com.revik.wdt.conformance.json.JsonNull
import com.revik.wdt.conformance.json.JsonNumber
import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.JsonString
import com.revik.wdt.conformance.json.JsonValue

private const val FIRST_PRINTABLE_CHARACTER = ' '
private const val ESCAPE_DIGITS = 4
private const val HEXADECIMAL_RADIX = 16

internal fun compactJson(value: JsonValue): String =
    when (value) {
        is JsonObject -> {
            value.members.entries.joinToString(",", "{", "}") { member ->
                "${quoted(member.key)}:${compactJson(member.value)}"
            }
        }

        is JsonArray -> {
            value.elements.joinToString(",", "[", "]") { element -> compactJson(element) }
        }

        is JsonString -> {
            quoted(value.text)
        }

        is JsonNumber -> {
            value.text
        }

        is JsonBoolean -> {
            value.value.toString()
        }

        JsonNull -> {
            "null"
        }
    }

private fun quoted(text: String): String =
    text.toList().joinToString("", "\"", "\"") { character ->
        when {
            character == '"' || character == '\\' -> {
                "\\$character"
            }

            character < FIRST_PRINTABLE_CHARACTER -> {
                "\\u" + character.code.toString(HEXADECIMAL_RADIX).padStart(ESCAPE_DIGITS, '0')
            }

            else -> {
                character.toString()
            }
        }
    }
