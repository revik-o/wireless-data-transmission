package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.parsed

class SasReveal(
    val responderNonce: SasValue,
) : ControlMessage(ControlMessageType.SAS_REVEAL),
    CodeExchangeMessage {
    override fun writeMembers(members: MemberWriter) {
        members.text("responderNonce", responderNonce.text)
    }

    companion object {
        internal fun read(members: MemberReader) =
            SasReveal(members.parsed("responderNonce", SasValue.Companion::parse))
    }
}
