package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.transfer.RestartReason
import com.revik.wdt.protocol.transfer.entryIndex

class EntryRestart private constructor(
    override val transferIdentifier: TransferIdentifier,
    val entryIndex: Long,
    val reason: RestartReason,
    val restartCount: Int,
    val sizeBytes: Long,
    val modifiedAtEpochMilliseconds: Long,
) : ControlMessage(ControlMessageType.ENTRY_RESTART),
    EntryMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .integer("entryIndex", entryIndex)
            .choice("reason", reason)
            .integer("restartCount", restartCount.toLong())
            .integer("sizeBytes", sizeBytes)
            .integer("modifiedAtEpochMilliseconds", modifiedAtEpochMilliseconds)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var entryIndex: Long? = null
        private var reason: RestartReason? = null
        private var restartCount: Int? = null
        private var sizeBytes: Long? = null
        private var modifiedAtEpochMilliseconds: Long? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun reason(reason: RestartReason) = apply { this.reason = reason }

        fun restartCount(restartCount: Int) = apply { this.restartCount = restartCount }

        fun sizeBytes(sizeBytes: Long) = apply { this.sizeBytes = sizeBytes }

        fun modifiedAtEpochMilliseconds(modifiedAtEpochMilliseconds: Long) =
            apply { this.modifiedAtEpochMilliseconds = modifiedAtEpochMilliseconds }

        fun build() =
            EntryRestart(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                reason = requireNotNull(reason) { "reason is required" },
                restartCount = requireNotNull(restartCount) { "restartCount is required" },
                sizeBytes = requireNotNull(sizeBytes) { "sizeBytes is required" },
                modifiedAtEpochMilliseconds =
                    requireNotNull(modifiedAtEpochMilliseconds) {
                        "modifiedAtEpochMilliseconds is required"
                    },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): EntryRestart {
            val restartCounts = 1L..ProtocolLimits.MAXIMUM_ENTRY_RESTARTS
            return builder()
                .transferIdentifier(members.transferIdentifier())
                .entryIndex(members.entryIndex())
                .reason(members.choice("reason", RestartReason.entries))
                .restartCount(members.integer("restartCount", restartCounts).toInt())
                .sizeBytes(members.integer("sizeBytes"))
                .modifiedAtEpochMilliseconds(members.integer("modifiedAtEpochMilliseconds"))
                .build()
        }
    }
}
