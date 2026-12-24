package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class PairingConfirmation(
    val isSasConfirmed: Boolean,
) : ControlMessage(ControlMessageType.PAIRING_CONFIRMATION),
    PairingMessage {
    override fun writeMembers(members: MemberWriter) {
        members.boolean("sasConfirmed", isSasConfirmed)
    }

    companion object {
        internal fun read(members: MemberReader) = PairingConfirmation(members.boolean("sasConfirmed"))
    }
}
