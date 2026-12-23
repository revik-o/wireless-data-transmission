package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol
import java.util.TreeMap
import java.util.TreeSet

class StrictJsonParser private constructor(
    text: String,
) {
    private val cursor = JsonCursor(text)
    private val stringScanner = JsonStringScanner(cursor)
    private val numberScanner = JsonNumberScanner(cursor)
    private var followsLexicalRules = true

    private fun parseDocument(): JsonDocument {
        cursor.skipWhitespace()
        checkProtocol(cursor.peek() == '{', ProtocolFailure.PROTOCOL_VIOLATION)
        val root = parseObject(depth = 1)
        cursor.skipWhitespace()
        checkProtocol(cursor.isAtEnd, ProtocolFailure.PROTOCOL_VIOLATION)
        return JsonDocument(root = root, followsLexicalRules = followsLexicalRules)
    }

    private fun parseValue(depth: Int): JsonValue =
        when (cursor.peek()) {
            '{' -> parseObject(depth + 1)
            '[' -> parseArray(depth + 1)
            '"' -> JsonValue.JsonText(parseText())
            't' -> parseLiteral("true", JsonValue.JsonBoolean(isTrue = true))
            'f' -> parseLiteral("false", JsonValue.JsonBoolean(isTrue = false))
            'n' -> parseLiteral("null", JsonValue.JsonForbidden)
            else -> numberScanner.scan()
        }.also { value -> followsLexicalRules = followsLexicalRules && value != JsonValue.JsonForbidden }

    private fun parseObject(depth: Int): JsonValue.JsonObject {
        val members = TreeMap<String, JsonValue>()
        val repeatedNames = TreeSet<String>()
        parseContainer('{', '}', depth) {
            val name = parseText()
            cursor.skipWhitespace()
            cursor.expect(':')
            cursor.skipWhitespace()
            if (members.put(name, parseValue(depth)) != null) {
                repeatedNames.add(name)
                followsLexicalRules = false
            }
        }
        return JsonValue.JsonObject(members, repeatedNames)
    }

    private fun parseArray(depth: Int): JsonValue.JsonArray {
        val elements = ArrayList<JsonValue>()
        parseContainer('[', ']', depth) { elements.add(parseValue(depth)) }
        return JsonValue.JsonArray(elements)
    }

    private fun parseContainer(
        openingCharacter: Char,
        closingCharacter: Char,
        depth: Int,
        parseElement: () -> Unit,
    ) {
        checkProtocol(depth <= ProtocolLimits.MAXIMUM_JSON_NESTING_DEPTH, ProtocolFailure.PROTOCOL_VIOLATION)
        cursor.expect(openingCharacter)
        cursor.skipWhitespace()
        if (cursor.consume(closingCharacter)) {
            return
        }
        do {
            cursor.skipWhitespace()
            parseElement()
            cursor.skipWhitespace()
        } while (cursor.consume(','))
        cursor.expect(closingCharacter)
    }

    private fun parseText(): String {
        val text = stringScanner.scan()
        followsLexicalRules = followsLexicalRules && !hasUnpairedSurrogate(text)
        return text
    }

    private fun hasUnpairedSurrogate(text: String): Boolean {
        var index = 0
        while (index < text.length) {
            val isPair = text[index].isHighSurrogate() && text.getOrNull(index + 1)?.isLowSurrogate() == true
            if (!isPair && text[index].isSurrogate()) {
                return true
            }
            index += if (isPair) 2 else 1
        }
        return false
    }

    private fun parseLiteral(
        literal: String,
        value: JsonValue,
    ): JsonValue {
        literal.forEach { expected -> cursor.expect(expected) }
        return value
    }

    companion object {
        fun parse(
            body: ByteArray,
            maximumByteCount: Int,
        ): JsonDocument {
            checkProtocol(body.size <= maximumByteCount, ProtocolFailure.PROTOCOL_VIOLATION)
            return StrictJsonParser(Utf8Text.decode(body)).parseDocument()
        }
    }
}
