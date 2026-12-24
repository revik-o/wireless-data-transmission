package com.revik.wdt.protocol.intent

import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.json.JsonWriter
import com.revik.wdt.protocol.json.MemberWriter

object ConnectionIntentEncoder {
    fun encode(intent: ConnectionIntent): ByteArray {
        val members = MemberWriter()
        val purposeName = ConnectionIntentDecoder.PURPOSE
        when (intent) {
            is ConnectionIntent.Control -> {
                members
                    .text(purposeName, ConnectionIntentDecoder.CONTROL_PURPOSE)
                    .text(ConnectionIntentDecoder.PAIRING_TOKEN, intent.pairingToken?.text)
            }

            is ConnectionIntent.TransferData -> {
                members
                    .text(purposeName, ConnectionIntentDecoder.TRANSFER_DATA_PURPOSE)
                    .text(ConnectionIntentDecoder.TRANSFER_IDENTIFIER, intent.transferIdentifier.text)
                    .integer(ConnectionIntentDecoder.STREAM_INDEX, intent.streamIndex.toLong())
            }

            ConnectionIntent.Presence -> {
                members.text(purposeName, ConnectionIntentDecoder.PRESENCE_PURPOSE)
            }
        }
        val payload = JsonWriter.write(members.build())
        refuseUnlessDecodable(payload)
        return payload
    }

    private fun refuseUnlessDecodable(payload: ByteArray) {
        try {
            ConnectionIntentDecoder.decode(payload)
        } catch (ignored: ProtocolException) {
            throw EncodingException()
        }
    }
}
