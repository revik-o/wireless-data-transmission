package com.revik.wdt.protocol.intent

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.JsonValue
import com.revik.wdt.protocol.json.StrictJsonParser

object ConnectionIntentDecoder {
    private const val PURPOSE = "connectionPurpose"
    private const val TRANSFER_IDENTIFIER = "transferIdentifier"
    private const val STREAM_INDEX = "streamIndex"
    private const val PAIRING_TOKEN = "pairingToken"

    fun decode(payload: ByteArray): ConnectionIntent {
        checkProtocol(
            payload.size in 1..ProtocolLimits.MAXIMUM_CONNECTION_INTENT_BYTES,
            ProtocolFailure.HANDSHAKE_MESSAGE_LENGTH,
        )
        return try {
            val document = StrictJsonParser.parse(payload, ProtocolLimits.MAXIMUM_CONNECTION_INTENT_BYTES)
            checkProtocol(document.followsLexicalRules, ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
            fromMembers(document.root.members)
        } catch (ignored: ProtocolException) {
            throw ProtocolException(ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
        }
    }

    private fun fromMembers(members: Map<String, JsonValue>): ConnectionIntent {
        val purpose = textOf(members[PURPOSE])
        val isTransferData = purpose == "transferData"
        checkProtocol(TRANSFER_IDENTIFIER in members == isTransferData, ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
        checkProtocol(STREAM_INDEX in members == isTransferData, ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
        checkProtocol(PAIRING_TOKEN !in members || purpose == "control", ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
        return when (purpose) {
            "control" -> ConnectionIntent.Control(members[PAIRING_TOKEN]?.let { token -> pairingToken(token) })
            "transferData" -> transferData(members)
            "presence" -> ConnectionIntent.Presence
            else -> invalid()
        }
    }

    private fun transferData(members: Map<String, JsonValue>): ConnectionIntent {
        val identifier = TransferIdentifier.parse(textOf(members[TRANSFER_IDENTIFIER])) ?: invalid()
        val streamIndex = (members[STREAM_INDEX] as? JsonValue.JsonInteger)?.number ?: invalid()
        checkProtocol(
            streamIndex in 1 until ProtocolLimits.MAXIMUM_PARALLEL_STREAMS,
            ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID,
        )
        return ConnectionIntent.TransferData(identifier, streamIndex.toInt())
    }

    private fun pairingToken(value: JsonValue): PairingToken = PairingToken.parse(textOf(value)) ?: invalid()

    private fun textOf(value: JsonValue?): String = (value as? JsonValue.JsonText)?.text ?: invalid()

    private fun invalid(): Nothing = throw ProtocolException(ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
}
