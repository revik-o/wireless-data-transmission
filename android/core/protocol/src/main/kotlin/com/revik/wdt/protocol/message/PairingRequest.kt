package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.optionalParsed

class PairingRequest(
    val pairingToken: PairingToken?,
) : ControlMessage(ControlMessageType.PAIRING_REQUEST),
    PairingMessage {
    override fun writeMembers(members: MemberWriter) {
        members.text("pairingToken", pairingToken?.text)
    }

    companion object {
        internal fun read(members: MemberReader) =
            PairingRequest(members.optionalParsed("pairingToken", PairingToken.Companion::parse))
    }
}
