package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class TransferContinue(
    override val transferIdentifier: TransferIdentifier,
) : ControlMessage(ControlMessageType.TRANSFER_CONTINUE),
    TransferMessage {
    override fun writeMembers(members: MemberWriter) {
        members.text("transferIdentifier", transferIdentifier.text)
    }

    companion object {
        internal fun read(members: MemberReader) = TransferContinue(members.transferIdentifier())
    }
}
