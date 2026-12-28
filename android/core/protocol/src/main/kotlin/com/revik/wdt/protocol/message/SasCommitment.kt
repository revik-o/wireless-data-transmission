package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.parsed

class SasCommitment(
    val commitment: SasValue,
) : ControlMessage(ControlMessageType.SAS_COMMITMENT),
    CodeExchangeMessage {
    override fun writeMembers(members: MemberWriter) {
        members.text("commitment", commitment.text)
    }

    companion object {
        internal fun read(members: MemberReader) =
            SasCommitment(members.parsed("commitment", SasValue.Companion::parse))
    }
}
