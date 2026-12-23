package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure

class JsonDocument(
    val root: JsonValue.JsonObject,
    val followsLexicalRules: Boolean,
) {
    fun requireMessageType(): String {
        val type = root.members[TYPE]
        if (type !is JsonValue.JsonText || TYPE in root.repeatedNames) {
            throw ProtocolException(ProtocolFailure.PROTOCOL_VIOLATION)
        }
        return type.text
    }

    private companion object {
        const val TYPE = "type"
    }
}
