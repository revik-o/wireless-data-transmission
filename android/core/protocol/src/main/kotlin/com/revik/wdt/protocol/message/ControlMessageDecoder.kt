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
    fun decode(
        body: ByteArray,
        offset: Int = 0,
        length: Int = body.size - offset,
    ): ReceivedControlMessage {
        val document = StrictJsonParser.parse(body, ProtocolLimits.MAXIMUM_CONTROL_JSON_BYTES, offset, length)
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
    ): FirstRecord {
        checkProtocol(body.size <= ProtocolLimits.MAXIMUM_FIRST_RECORD_BYTES, ProtocolFailure.PROTOCOL_VIOLATION)
        val message =
            when (val received = decode(body)) {
                is ReceivedControlMessage.Valid -> received.message
                is ReceivedControlMessage.Malformed -> received.handledAsError
                ReceivedControlMessage.UnsupportedType -> null
            }
        return when {
            message is DeviceHello -> FirstRecord.Hello(message)
            message is ErrorMessage && isFromResponder -> FirstRecord.Refused(message)
            else -> throw ProtocolException(ProtocolFailure.PROTOCOL_VIOLATION)
        }
    }

    private fun decodeMembers(
        type: ControlMessageType,
        document: JsonDocument,
    ): ReceivedControlMessage =
        try {
            val members = MemberReader(document.root.members, ProtocolFailure.MALFORMED_MESSAGE)
            ReceivedControlMessage.Valid(type.read(members))
        } catch (ignored: ProtocolException) {
            malformed(type, document)
        }

    private fun malformed(
        type: ControlMessageType,
        document: JsonDocument,
    ) = ReceivedControlMessage.Malformed(type, document.readableTransferIdentifier())
}
