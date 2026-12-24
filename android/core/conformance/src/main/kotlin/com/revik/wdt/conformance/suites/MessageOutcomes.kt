package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonNull
import com.revik.wdt.conformance.json.JsonString
import com.revik.wdt.conformance.vectors.MessageVectorCase
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.ReceivedControlMessage

internal object MessageOutcomes {
    private const val READABLE_IDENTIFIER = "readableTransferIdentifier"

    fun bodyOf(case: MessageVectorCase): ByteArray =
        case.fields.optionalString("bodyHex")?.let { text -> hexadecimalBytes(text) }
            ?: case.fields.requireString("json").encodeToByteArray()

    fun ofFirstRecord(
        case: MessageVectorCase,
        isFromResponder: Boolean,
    ): String {
        val body = bodyOf(case)
        val message = ControlMessageDecoder.decodeFirstRecord(body, isFromResponder)
        val received = ControlMessageDecoder.decode(body)
        return when {
            received !is ReceivedControlMessage.Malformed -> validOutcome(message, case)
            message != received.handledAsError -> "first record replaced by another message"
            else -> malformedOutcome(received, case, isIdentifierRequired = false)
        }
    }

    fun ofMessage(
        case: MessageVectorCase,
        isIdentifierRequired: Boolean,
    ): String =
        when (val received = ControlMessageDecoder.decode(bodyOf(case))) {
            is ReceivedControlMessage.Valid -> validOutcome(received.message, case)
            is ReceivedControlMessage.Malformed -> malformedOutcome(received, case, isIdentifierRequired)
            is ReceivedControlMessage.NotImplemented -> "notImplemented ${received.type.wireName}"
            ReceivedControlMessage.UnsupportedType -> "unsupportedMessageType"
        }

    private fun validOutcome(
        message: ControlMessage,
        case: MessageVectorCase,
    ): String {
        val expected =
            case.fields.optionalObject("decoded")?.let { decoded -> plainValue(decoded) }
                ?: plainValueOf(bodyOf(case))
        val encoded = ControlMessageEncoder.encode(message)
        val again = ControlMessageDecoder.decode(encoded) as? ReceivedControlMessage.Valid
        return when {
            messageFields(message) != expected -> "valid with other fields"
            plainValueOf(encoded) != expected -> "valid but encoded with other members"
            again?.message != message -> "valid but not equal after encoding"
            else -> "valid"
        }
    }

    private fun malformedOutcome(
        received: ReceivedControlMessage.Malformed,
        case: MessageVectorCase,
        isIdentifierRequired: Boolean,
    ): String {
        val expected = case.fields.members[READABLE_IDENTIFIER]
        val actualIdentifier = received.transferIdentifier?.text
        val isAsExpected =
            when (expected) {
                null -> !isIdentifierRequired
                JsonNull -> actualIdentifier == null
                else -> actualIdentifier == (expected as JsonString).text
            }
        val handledAs = received.handledAsError
        return when {
            !isAsExpected -> "malformed with $READABLE_IDENTIFIER $actualIdentifier"
            handledAs == null -> "malformedMessage"
            handledAs.code != ErrorCode.INTERNAL_ERROR -> "handled as ${handledAs.code.wireName}"
            handledAs.transferIdentifier?.text != actualIdentifier -> "handled with another identifier"
            handledAs.detail != null -> "handled with a detail"
            else -> "handledAsInternalError"
        }
    }
}
