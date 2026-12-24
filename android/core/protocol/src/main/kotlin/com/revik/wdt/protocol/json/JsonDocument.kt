package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.identity.TransferIdentifier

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

    fun readableTransferIdentifier(): TransferIdentifier? {
        val value = root.members[TRANSFER_IDENTIFIER] as? JsonValue.JsonText
        return value?.takeUnless { TRANSFER_IDENTIFIER in root.repeatedNames }?.let { identifier ->
            TransferIdentifier.parse(identifier.text)
        }
    }

    private companion object {
        const val TYPE = "type"
        const val TRANSFER_IDENTIFIER = "transferIdentifier"
    }
}
