package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class TransferCompleted private constructor(
    override val transferIdentifier: TransferIdentifier,
    val verifiedEntryCount: Long,
    val failedEntryCount: Long,
    val receivedBytes: Long,
) : ControlMessage(ControlMessageType.TRANSFER_COMPLETED),
    TransferMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .integer("verifiedEntryCount", verifiedEntryCount)
            .integer("failedEntryCount", failedEntryCount)
            .integer("receivedBytes", receivedBytes)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var verifiedEntryCount: Long? = null
        private var failedEntryCount: Long? = null
        private var receivedBytes: Long? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun verifiedEntryCount(verifiedEntryCount: Long) = apply { this.verifiedEntryCount = verifiedEntryCount }

        fun failedEntryCount(failedEntryCount: Long) = apply { this.failedEntryCount = failedEntryCount }

        fun receivedBytes(receivedBytes: Long) = apply { this.receivedBytes = receivedBytes }

        fun build() =
            TransferCompleted(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                verifiedEntryCount = requireNotNull(verifiedEntryCount) { "verifiedEntryCount is required" },
                failedEntryCount = requireNotNull(failedEntryCount) { "failedEntryCount is required" },
                receivedBytes = requireNotNull(receivedBytes) { "receivedBytes is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): TransferCompleted {
            val entryCounts = 0..ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER
            return builder()
                .transferIdentifier(members.transferIdentifier())
                .verifiedEntryCount(members.integer("verifiedEntryCount", entryCounts))
                .failedEntryCount(members.integer("failedEntryCount", entryCounts))
                .receivedBytes(members.integer("receivedBytes"))
                .build()
        }
    }
}
