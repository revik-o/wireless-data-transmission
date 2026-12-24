package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol
import com.revik.wdt.protocol.json.JsonDocument
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.StrictJsonParser
import com.revik.wdt.protocol.named

object ControlMessageDecoder {
    fun decode(body: ByteArray): ReceivedControlMessage {
        val document = StrictJsonParser.parse(body, ProtocolLimits.MAXIMUM_CONTROL_JSON_BYTES)
        val wireName = document.requireMessageType()
        val type =
            ControlMessageType.entries.named(wireName)
                ?: return ReceivedControlMessage.UnsupportedType
        return if (document.followsLexicalRules) {
            decodeMembers(type, document)
        } else {
            malformed(type, document)
        }
    }

    fun decodeFirstRecord(
        body: ByteArray,
        isFromResponder: Boolean,
    ): ControlMessage {
        checkProtocol(body.size <= ProtocolLimits.MAXIMUM_FIRST_RECORD_BYTES, ProtocolFailure.PROTOCOL_VIOLATION)
        val message =
            when (val received = decode(body)) {
                is ReceivedControlMessage.Valid -> received.message
                is ReceivedControlMessage.Malformed -> received.handledAsError
                else -> null
            }
        val isAllowed = message is DeviceHello || (message is ErrorMessage && isFromResponder)
        if (message == null || !isAllowed) {
            throw ProtocolException(ProtocolFailure.PROTOCOL_VIOLATION)
        }
        return message
    }

    private fun decodeMembers(
        type: ControlMessageType,
        document: JsonDocument,
    ): ReceivedControlMessage {
        val read = type.read ?: return ReceivedControlMessage.NotImplemented(type)
        return try {
            val members = MemberReader(document.root.members, ProtocolFailure.MALFORMED_MESSAGE)
            ReceivedControlMessage.Valid(read(members))
        } catch (ignored: ProtocolException) {
            malformed(type, document)
        }
    }

    private fun malformed(
        type: ControlMessageType,
        document: JsonDocument,
    ) = ReceivedControlMessage.Malformed(type, document.readableTransferIdentifier())
}
