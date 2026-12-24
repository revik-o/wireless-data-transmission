package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.transfer.EntryUnavailableReason
import com.revik.wdt.protocol.transfer.entryIndex

class EntryUnavailable private constructor(
    override val transferIdentifier: TransferIdentifier,
    val entryIndex: Long,
    val reason: EntryUnavailableReason,
) : ControlMessage(ControlMessageType.ENTRY_UNAVAILABLE),
    EntryMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .integer("entryIndex", entryIndex)
            .choice("reason", reason)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var entryIndex: Long? = null
        private var reason: EntryUnavailableReason? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun reason(reason: EntryUnavailableReason) = apply { this.reason = reason }

        fun build() =
            EntryUnavailable(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                reason = requireNotNull(reason) { "reason is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): EntryUnavailable =
            builder()
                .transferIdentifier(members.transferIdentifier())
                .entryIndex(members.entryIndex())
                .reason(members.choice("reason", EntryUnavailableReason.entries))
                .build()
    }
}
