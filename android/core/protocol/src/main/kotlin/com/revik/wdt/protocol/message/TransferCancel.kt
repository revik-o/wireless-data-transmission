package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.transfer.TransferCancelReason

class TransferCancel(
    override val transferIdentifier: TransferIdentifier,
    val reason: TransferCancelReason,
) : ControlMessage(ControlMessageType.TRANSFER_CANCEL),
    TransferMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .choice("reason", reason)
    }

    companion object {
        internal fun read(members: MemberReader) =
            TransferCancel(members.transferIdentifier(), members.choice("reason", TransferCancelReason.entries))
    }
}
