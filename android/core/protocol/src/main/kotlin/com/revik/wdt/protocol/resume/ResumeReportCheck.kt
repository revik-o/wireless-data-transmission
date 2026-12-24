package com.revik.wdt.protocol.resume

import com.revik.wdt.protocol.message.ResumeState
import com.revik.wdt.protocol.transfer.PartialEntry
import java.util.concurrent.atomic.AtomicBoolean

class ResumeReportCheck private constructor(
    private val previousPages: PreviousPages?,
) {
    private val isUsed = AtomicBoolean()

    constructor() : this(null)

    fun checkPage(
        page: ResumeState,
        journal: SenderJournalLookup,
    ): ResumePageVerdict {
        check(isUsed.compareAndSet(false, true)) { "a resume report check takes one page" }
        if (!page.followsMessageRules()) {
            return ResumePageVerdict.Malformed
        }
        val span = entryIndexSpan(page)
        val partialEntries =
            if (fitsReport(page, span, journal)) partialEntriesOfCurrentContent(page.partialEntries, journal) else null
        return if (partialEntries == null) {
            ResumePageVerdict.Malformed
        } else {
            accept(page.withPartialEntries(partialEntries), span)
        }
    }

    private fun entryIndexSpan(page: ResumeState): LongRange? {
        val rangeLists = listOf(page.completedEntryIndexRanges.ranges, page.failedEntryIndexRanges.ranges)
        val lowestIndexes =
            rangeLists.mapNotNull { ranges -> ranges.firstOrNull()?.first } +
                listOfNotNull(page.partialEntries.firstOrNull()?.entryIndex)
        val highestIndexes =
            rangeLists.mapNotNull { ranges -> ranges.lastOrNull()?.last } +
                listOfNotNull(page.partialEntries.lastOrNull()?.entryIndex)
        val lowest = lowestIndexes.minOrNull()
        val highest = highestIndexes.maxOrNull()
        return if (lowest == null || highest == null) null else lowest..highest
    }

    private fun fitsReport(
        page: ResumeState,
        span: LongRange?,
        journal: SenderJournalLookup,
    ): Boolean =
        if (previousPages == null) {
            (span != null || page.isResumeStateComplete) && page.manifestEntryCount <= journal.listedEntryCount()
        } else {
            page.manifestEntryCount == previousPages.manifestEntryCount &&
                span != null &&
                span.first > previousPages.highestEntryIndex
        }

    private fun partialEntriesOfCurrentContent(
        reportedEntries: List<PartialEntry>,
        journal: SenderJournalLookup,
    ): List<PartialEntry>? {
        val currentEntries = mutableListOf<PartialEntry>()
        val allFit =
            reportedEntries.all { entry ->
                val journaled = journal.journaledEntry(entry.entryIndex)
                val isOfCurrentContent = journaled != null && entry.restartCount == journaled.restartCount
                if (isOfCurrentContent) {
                    currentEntries.add(entry)
                }
                journaled != null &&
                    (
                        entry.restartCount < journaled.restartCount ||
                            (isOfCurrentContent && journaled.hasAllChunksOf(entry.verifiedChunkIndexRanges))
                    )
            }
        return currentEntries.takeIf { allFit }
    }

    private fun accept(
        page: ResumeState,
        span: LongRange?,
    ): ResumePageVerdict {
        val acceptedPage = AcceptedResumePage(page)
        return if (span == null || page.isResumeStateComplete) {
            ResumePageVerdict.Completes(acceptedPage)
        } else {
            val nextPageCheck = ResumeReportCheck(PreviousPages(page.manifestEntryCount, span.last))
            ResumePageVerdict.Continues(acceptedPage, nextPageCheck)
        }
    }

    private class PreviousPages(
        val manifestEntryCount: Long,
        val highestEntryIndex: Long,
    )
}
