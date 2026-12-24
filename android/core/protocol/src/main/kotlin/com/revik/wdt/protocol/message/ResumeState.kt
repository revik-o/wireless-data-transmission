package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.objects
import com.revik.wdt.protocol.transfer.EntryIndexRanges
import com.revik.wdt.protocol.transfer.IndexRange
import com.revik.wdt.protocol.transfer.PartialEntry
import com.revik.wdt.protocol.transfer.entryIndexRanges
import com.revik.wdt.protocol.transfer.indexRanges

class ResumeState private constructor(
    override val transferIdentifier: TransferIdentifier,
    val manifestEntryCount: Long,
    val completedEntryIndexRanges: EntryIndexRanges,
    val failedEntryIndexRanges: EntryIndexRanges,
    val partialEntries: List<PartialEntry>,
    val isResumeStateComplete: Boolean,
) : ControlMessage(ControlMessageType.RESUME_STATE),
    TransferMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .integer("manifestEntryCount", manifestEntryCount)
            .indexRanges("completedEntryIndexRanges", completedEntryIndexRanges.ranges)
            .indexRanges("failedEntryIndexRanges", failedEntryIndexRanges.ranges)
            .array("partialEntries", partialEntries.map { entry -> entry.toJson() })
            .boolean("resumeStateComplete", isResumeStateComplete)
    }

    internal fun withPartialEntries(partialEntries: List<PartialEntry>): ResumeState =
        builder()
            .transferIdentifier(transferIdentifier)
            .manifestEntryCount(manifestEntryCount)
            .completedEntryIndexRanges(completedEntryIndexRanges)
            .failedEntryIndexRanges(failedEntryIndexRanges)
            .partialEntries(partialEntries)
            .isResumeStateComplete(isResumeStateComplete)
            .build()

    internal fun followsMessageRules(): Boolean =
        keepsItsNumbersWithinBounds() &&
            listsPartialEntriesInAscendingOrder() &&
            keepsItsKindsApart() &&
            staysBelowManifestEntryCount()

    private fun keepsItsNumbersWithinBounds(): Boolean =
        manifestEntryCount in 0..ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER &&
            partialEntries.all { entry ->
                entry.entryIndex in 0..ProtocolLimits.MAXIMUM_ENTRY_INDEX &&
                    entry.restartCount in 0..ProtocolLimits.MAXIMUM_ENTRY_RESTARTS
            }

    private fun keepsItsKindsApart(): Boolean {
        val settledRanges = completedEntryIndexRanges.ranges + failedEntryIndexRanges.ranges
        val settled = settledRanges.sortedBy { range -> range.first }
        return settled.zipWithNext().all { (previous, next) -> previous.last < next.first } &&
            partialEntries.none { entry -> settled.covers(entry.entryIndex) }
    }

    private fun listsPartialEntriesInAscendingOrder(): Boolean =
        partialEntries.zipWithNext().all { (previous, next) -> previous.entryIndex < next.entryIndex }

    private fun staysBelowManifestEntryCount(): Boolean =
        listOf(completedEntryIndexRanges.ranges, failedEntryIndexRanges.ranges).all { ranges ->
            ranges.isEmpty() || ranges.last().last < manifestEntryCount
        } &&
            partialEntries.all { entry ->
                entry.entryIndex < manifestEntryCount || entry.verifiedChunkIndexRanges.ranges.isEmpty()
            }

    private fun List<IndexRange>.covers(entryIndex: Long): Boolean =
        binarySearch { range ->
            if (range.last < entryIndex) -1 else range.first.compareTo(entryIndex).coerceAtLeast(0)
        } >= 0

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var manifestEntryCount: Long? = null
        private var completedEntryIndexRanges: EntryIndexRanges? = null
        private var failedEntryIndexRanges: EntryIndexRanges? = null
        private var partialEntries: List<PartialEntry>? = null
        private var isResumeStateComplete: Boolean? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun manifestEntryCount(manifestEntryCount: Long) = apply { this.manifestEntryCount = manifestEntryCount }

        fun completedEntryIndexRanges(completedEntryIndexRanges: EntryIndexRanges) =
            apply { this.completedEntryIndexRanges = completedEntryIndexRanges }

        fun failedEntryIndexRanges(failedEntryIndexRanges: EntryIndexRanges) =
            apply { this.failedEntryIndexRanges = failedEntryIndexRanges }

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
        fun builder() = Builder()

        internal fun read(members: MemberReader): ResumeState {
            val message =
                builder()
                    .transferIdentifier(members.transferIdentifier())
                    .manifestEntryCount(members.integer("manifestEntryCount"))
                    .completedEntryIndexRanges(members.entryIndexRanges("completedEntryIndexRanges"))
                    .failedEntryIndexRanges(members.entryIndexRanges("failedEntryIndexRanges"))
                    .partialEntries(
                        members.objects("partialEntries", 0..Int.MAX_VALUE).map { entry -> PartialEntry.read(entry) },
                    ).isResumeStateComplete(members.boolean("resumeStateComplete"))
                    .build()
            members.refuseUnless(message.followsMessageRules())
            return message
        }
    }
}
