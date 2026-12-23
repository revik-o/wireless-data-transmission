package com.revik.wdt.conformance.json

import java.io.Reader

class JsonReader private constructor(
    private val source: JsonCharacterSource,
) {
    private val stringReader = JsonStringReader(source)
    private val numberReader = JsonNumberReader(source)

    private fun readDocument(): JsonValue {
        source.skipWhitespace()
        val value = readValue()
        source.skipWhitespace()
        if (!source.isAtEnd) {
            source.fail("unexpected content after the document")
        }
        return value
    }

    private fun readValue(): JsonValue =
        when (source.peek()) {
            '{' -> readObject()
            '[' -> readArray()
            '"' -> JsonString(stringReader.read())
            't' -> readLiteral("true", JsonBoolean.TRUE)
            'f' -> readLiteral("false", JsonBoolean.FALSE)
            'n' -> readLiteral("null", JsonNull)
            else -> JsonNumber(numberReader.read())
        }

    private fun readObject(): JsonObject {
        val members = LinkedHashMap<String, JsonValue>()
        source.expect('{')
        source.skipWhitespace()
        if (source.peek() == '}') {
            source.next()
        } else {
            do {
                readMember(members)
            } while (readSeparator('}'))
        }
        return JsonObject(members)
    }

    private fun readMember(members: MutableMap<String, JsonValue>) {
        source.skipWhitespace()
        val name = stringReader.read()
        if (members.containsKey(name)) {
            source.fail("repeated member name $name")
        }
        source.skipWhitespace()
        source.expect(':')
        source.skipWhitespace()
        members[name] = readValue()
        source.skipWhitespace()
    }

    private fun readArray(): JsonArray {
        val elements = ArrayList<JsonValue>()
        source.expect('[')
        source.skipWhitespace()
        if (source.peek() == ']') {
            source.next()
        } else {
            do {
                source.skipWhitespace()
                elements.add(readValue())
                source.skipWhitespace()
            } while (readSeparator(']'))
        }
        return JsonArray(elements)
    }

    private fun readSeparator(closingCharacter: Char): Boolean =
        when (source.next()) {
            ',' -> true
            closingCharacter -> false
            else -> source.fail("expected ',' or '$closingCharacter'")
        }

    private fun readLiteral(
        literal: String,
        value: JsonValue,
    ): JsonValue {
        literal.forEach { expectedCharacter -> source.expect(expectedCharacter) }
        return value
    }

    companion object {
        fun read(reader: Reader): JsonValue = JsonReader(JsonCharacterSource(reader)).readDocument()
    }
}
