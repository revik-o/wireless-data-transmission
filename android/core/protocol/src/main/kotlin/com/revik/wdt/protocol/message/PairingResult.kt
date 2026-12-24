package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.optionalChoice

class PairingResult(
    val failureReason: PairingFailureReason?,
) : ControlMessage(ControlMessageType.PAIRING_RESULT),
    PairingMessage {
    val isTrusted: Boolean get() = failureReason == null

    override fun writeMembers(members: MemberWriter) {
        members.boolean("trusted", isTrusted).choice("failureReason", failureReason)
    }

    companion object {
        internal fun read(members: MemberReader): PairingResult {
            val isTrusted = members.boolean("trusted")
            val failureReason = members.optionalChoice("failureReason", PairingFailureReason.entries)
            members.refuseUnless(isTrusted == (failureReason == null))
            return PairingResult(failureReason)
        }
    }
}
