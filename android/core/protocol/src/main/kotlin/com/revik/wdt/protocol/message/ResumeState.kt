package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.objects
import com.revik.wdt.protocol.transfer.IndexRange
import com.revik.wdt.protocol.transfer.PartialEntry
import com.revik.wdt.protocol.transfer.indexRanges

class ResumeState private constructor(
    override val transferIdentifier: TransferIdentifier,
    val manifestEntryCount: Long,
    val completedEntryIndexRanges: List<IndexRange>,
    val failedEntryIndexRanges: List<IndexRange>,
    val partialEntries: List<PartialEntry>,
    val isResumeStateComplete: Boolean,
) : ControlMessage(ControlMessageType.RESUME_STATE),
    TransferMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .integer("manifestEntryCount", manifestEntryCount)
            .indexRanges("completedEntryIndexRanges", completedEntryIndexRanges)
            .indexRanges("failedEntryIndexRanges", failedEntryIndexRanges)
            .array("partialEntries", partialEntries.map { entry -> entry.toJson() })
            .boolean("resumeStateComplete", isResumeStateComplete)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var manifestEntryCount: Long? = null
        private var completedEntryIndexRanges: List<IndexRange>? = null
        private var failedEntryIndexRanges: List<IndexRange>? = null
        private var partialEntries: List<PartialEntry>? = null
        private var isResumeStateComplete: Boolean? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun manifestEntryCount(manifestEntryCount: Long) = apply { this.manifestEntryCount = manifestEntryCount }

        fun completedEntryIndexRanges(completedEntryIndexRanges: List<IndexRange>) =
            apply { this.completedEntryIndexRanges = completedEntryIndexRanges.toList() }

        fun failedEntryIndexRanges(failedEntryIndexRanges: List<IndexRange>) =
            apply { this.failedEntryIndexRanges = failedEntryIndexRanges.toList() }

        fun partialEntries(partialEntries: List<PartialEntry>) = apply { this.partialEntries = partialEntries.toList() }

        fun isResumeStateComplete(isResumeStateComplete: Boolean) =
            apply { this.isResumeStateComplete = isResumeStateComplete }

        fun build() =
            ResumeState(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                manifestEntryCount = requireNotNull(manifestEntryCount) { "manifestEntryCount is required" },
                completedEntryIndexRanges =
                    requireNotNull(completedEntryIndexRanges) { "completedEntryIndexRanges is required" },
                failedEntryIndexRanges =
                    requireNotNull(failedEntryIndexRanges) { "failedEntryIndexRanges is required" },
                partialEntries = requireNotNull(partialEntries) { "partialEntries is required" },
                isResumeStateComplete =
                    requireNotNull(isResumeStateComplete) { "isResumeStateComplete is required" },
            )
    }

    companion object {
        private const val MAXIMUM_ENTRY_INDEX = ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER - 1

        fun builder() = Builder()

        internal fun read(members: MemberReader): ResumeState {
            val completed = members.indexRanges("completedEntryIndexRanges", MAXIMUM_ENTRY_INDEX)
            val failed = members.indexRanges("failedEntryIndexRanges", MAXIMUM_ENTRY_INDEX)
            val partial =
                members.objects("partialEntries", 0..Int.MAX_VALUE).map { entry -> PartialEntry.read(entry) }
            val settled = (completed + failed).sortedBy { range -> range.first }
            members.refuseUnless(settled.zipWithNext().all { (previous, next) -> previous.last < next.first })
            members.refuseUnless(partial.none { entry -> settled.covers(entry.entryIndex) })
            val entryCounts = 0..ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER
            return builder()
                .transferIdentifier(members.transferIdentifier())
                .manifestEntryCount(members.integer("manifestEntryCount", entryCounts))
                .completedEntryIndexRanges(completed)
                .failedEntryIndexRanges(failed)
                .partialEntries(partial)
                .isResumeStateComplete(members.boolean("resumeStateComplete"))
                .build()
        }

        private fun List<IndexRange>.covers(entryIndex: Long): Boolean =
            binarySearch { range ->
                if (range.last < entryIndex) -1 else range.first.compareTo(entryIndex).coerceAtLeast(0)
            } >= 0
    }
}
