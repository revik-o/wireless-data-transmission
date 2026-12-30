package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonNull
import com.revik.wdt.conformance.json.JsonNumber
import com.revik.wdt.conformance.json.JsonString
import com.revik.wdt.conformance.vectors.MessageVectorCase
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.FirstRecord
import com.revik.wdt.protocol.message.ManifestBatch
import com.revik.wdt.protocol.message.MessageOrigin
import com.revik.wdt.protocol.message.ReceivedControlMessage
import com.revik.wdt.protocol.message.TransferDecision
import com.revik.wdt.protocol.message.TransferOffer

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
        val message =
            when (val first = ControlMessageDecoder.decodeFirstRecord(body, isFromResponder)) {
                is FirstRecord.Hello -> first.deviceHello
                is FirstRecord.Refused -> first.error
            }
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
            else -> contextOutcome(message, case)
        }
    }

    private fun contextOutcome(
        message: ControlMessage,
        case: MessageVectorCase,
    ): String {
        val context = case.fields.optionalObject("context")
        val receiverHello = context?.optionalObject("receiverDeviceHello")
        val offerItemCount = context?.members?.get("offerItemCount") as? JsonNumber
        if (message is TransferDecision && receiverHello != null) {
            val receiverStreams = receiverHello.requireInteger("maximumParallelStreams").toInt()
            message.checkAgainstReceiver(receiverStreams, MessageOrigin.RECEIVED)
        }
        if (message is ManifestBatch && offerItemCount != null) {
            message.checkAgainstOffer(offerItemCount.toLong(), MessageOrigin.RECEIVED)
        }
        val isDeclined = message is TransferOffer && !message.meetsClipboardRequirements()
        return if (isDeclined) "declined" else "valid"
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
