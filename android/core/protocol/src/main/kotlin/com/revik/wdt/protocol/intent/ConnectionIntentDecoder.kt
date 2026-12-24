package com.revik.wdt.protocol.intent

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.StrictJsonParser
import com.revik.wdt.protocol.json.optionalParsed
import com.revik.wdt.protocol.json.parsed

object ConnectionIntentDecoder {
    internal const val PURPOSE = "connectionPurpose"
    internal const val TRANSFER_IDENTIFIER = "transferIdentifier"
    internal const val STREAM_INDEX = "streamIndex"
    internal const val PAIRING_TOKEN = "pairingToken"
    internal const val CONTROL_PURPOSE = "control"
    internal const val TRANSFER_DATA_PURPOSE = "transferData"
    internal const val PRESENCE_PURPOSE = "presence"

    fun decode(payload: ByteArray): ConnectionIntent {
        checkProtocol(
            payload.size in 1..ProtocolLimits.MAXIMUM_CONNECTION_INTENT_BYTES,
            ProtocolFailure.HANDSHAKE_MESSAGE_LENGTH,
        )
        return try {
            val document = StrictJsonParser.parse(payload, ProtocolLimits.MAXIMUM_CONNECTION_INTENT_BYTES)
            val members = MemberReader(document.root.members, ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
            members.refuseUnless(document.followsLexicalRules)
            read(members)
        } catch (ignored: ProtocolException) {
            throw ProtocolException(ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID)
        }
    }

    private fun read(members: MemberReader): ConnectionIntent {
        val purpose = members.text(PURPOSE)
        val isTransferData = purpose == TRANSFER_DATA_PURPOSE
        members.refuseUnless((TRANSFER_IDENTIFIER in members) == isTransferData)
        members.refuseUnless((STREAM_INDEX in members) == isTransferData)
        members.refuseUnless(PAIRING_TOKEN !in members || purpose == CONTROL_PURPOSE)
        return when (purpose) {
            CONTROL_PURPOSE -> ConnectionIntent.Control(members.optionalParsed(PAIRING_TOKEN, PairingToken::parse))
            TRANSFER_DATA_PURPOSE -> transferData(members)
            PRESENCE_PURPOSE -> ConnectionIntent.Presence
            else -> members.refuse()
        }
    }

    private fun transferData(members: MemberReader): ConnectionIntent {
        val transferIdentifier = members.parsed(TRANSFER_IDENTIFIER, TransferIdentifier::parse)
        val streamIndex = members.integer(STREAM_INDEX, 1L until ProtocolLimits.MAXIMUM_PARALLEL_STREAMS)
        return ConnectionIntent.TransferData(transferIdentifier, streamIndex.toInt())
    }
}
