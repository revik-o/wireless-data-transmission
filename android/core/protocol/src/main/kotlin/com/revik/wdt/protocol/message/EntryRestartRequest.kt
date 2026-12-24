package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.transfer.RestartReason
import com.revik.wdt.protocol.transfer.entryIndex

class EntryRestartRequest private constructor(
    override val transferIdentifier: TransferIdentifier,
    val entryIndex: Long,
    val reason: RestartReason,
    val restartCount: Int,
) : ControlMessage(ControlMessageType.ENTRY_RESTART_REQUEST),
    EntryMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .integer("entryIndex", entryIndex)
            .choice("reason", reason)
            .integer("restartCount", restartCount.toLong())
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var entryIndex: Long? = null
        private var reason: RestartReason? = null
        private var restartCount: Int? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun reason(reason: RestartReason) = apply { this.reason = reason }

        fun restartCount(restartCount: Int) = apply { this.restartCount = restartCount }

        fun build() =
            EntryRestartRequest(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                reason = requireNotNull(reason) { "reason is required" },
                restartCount = requireNotNull(restartCount) { "restartCount is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): EntryRestartRequest {
            val restartCounts = 0L..ProtocolLimits.MAXIMUM_ENTRY_RESTARTS
            return builder()
                .transferIdentifier(members.transferIdentifier())
                .entryIndex(members.entryIndex())
                .reason(members.choice("reason", RestartReason.entries))
                .restartCount(members.integer("restartCount", restartCounts).toInt())
                .build()
        }
    }
}
