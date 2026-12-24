package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.transfer.TransferPauseReason

class TransferPause(
    override val transferIdentifier: TransferIdentifier,
    val reason: TransferPauseReason,
) : ControlMessage(ControlMessageType.TRANSFER_PAUSE),
    TransferMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .choice("reason", reason)
    }

    companion object {
        internal fun read(members: MemberReader) =
            TransferPause(members.transferIdentifier(), members.choice("reason", TransferPauseReason.entries))
    }
}
