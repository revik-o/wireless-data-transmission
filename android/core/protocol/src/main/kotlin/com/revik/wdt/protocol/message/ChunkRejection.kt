package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.transfer.ChunkRejectionReason
import com.revik.wdt.protocol.transfer.entryIndex

class ChunkRejection private constructor(
    override val transferIdentifier: TransferIdentifier,
    val entryIndex: Long,
    val chunkIndex: Long,
    val reason: ChunkRejectionReason,
) : ControlMessage(ControlMessageType.CHUNK_REJECTION),
    EntryMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .integer("entryIndex", entryIndex)
            .integer("chunkIndex", chunkIndex)
            .choice("reason", reason)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var entryIndex: Long? = null
        private var chunkIndex: Long? = null
        private var reason: ChunkRejectionReason? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun chunkIndex(chunkIndex: Long) = apply { this.chunkIndex = chunkIndex }

        fun reason(reason: ChunkRejectionReason) = apply { this.reason = reason }

        fun build() =
            ChunkRejection(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                chunkIndex = requireNotNull(chunkIndex) { "chunkIndex is required" },
                reason = requireNotNull(reason) { "reason is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): ChunkRejection {
            val chunkIndexes = 0..ProtocolLimits.MAXIMUM_CHUNK_INDEX
            return builder()
                .transferIdentifier(members.transferIdentifier())
                .entryIndex(members.entryIndex())
                .chunkIndex(members.integer("chunkIndex", chunkIndexes))
                .reason(members.choice("reason", ChunkRejectionReason.entries))
                .build()
        }
    }
}
