package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.parsed

class SasNonce(
    val initiatorNonce: SasValue,
) : ControlMessage(ControlMessageType.SAS_NONCE),
    CodeExchangeMessage {
    override fun writeMembers(members: MemberWriter) {
        members.text("initiatorNonce", initiatorNonce.text)
    }

    companion object {
        internal fun read(members: MemberReader) = SasNonce(members.parsed("initiatorNonce", SasValue.Companion::parse))
    }
}
