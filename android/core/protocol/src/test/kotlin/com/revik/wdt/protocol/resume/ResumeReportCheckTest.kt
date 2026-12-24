package com.revik.wdt.protocol.resume

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.allocatedBytesBy
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.message.ResumeState
import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.transfer.ChunkIndexRanges
import com.revik.wdt.protocol.transfer.EntryIndexRanges
import com.revik.wdt.protocol.transfer.IndexRange
import com.revik.wdt.protocol.transfer.PartialEntry
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicIntegerArray
import kotlin.concurrent.thread
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertIs
import kotlin.test.assertSame
import kotlin.test.assertTrue

class ResumeReportCheckTest {
    private val journal = PermissiveJournal()

    @Test
    fun `takes one page for each check, whatever the verdict was`() {
        val pages =
            listOf(
                page(completed = ranges(0L..0L), isComplete = false),
                page(completed = ranges(0L..0L)),
                page(completed = ranges(COUNT..COUNT)),
            )

        val verdicts =
            pages.map { reported ->
                val check = ResumeReportCheck()
                val verdict = check.checkPage(reported, journal)
                assertFailsWith<IllegalStateException> { check.checkPage(reported, journal) }
                verdict
            }

        assertIs<ResumePageVerdict.Continues>(verdicts[0])
        assertIs<ResumePageVerdict.Completes>(verdicts[1])
        assertEquals(ResumePageVerdict.Malformed, verdicts[2])
    }

    @Test
    fun `gives a check to only one of two threads that ask at the same time`() {
        val checks = List(SIMULTANEOUS_ATTEMPTS) { ResumeReportCheck() }
        val verdicts = AtomicIntegerArray(SIMULTANEOUS_ATTEMPTS)
        val arrivals = AtomicInteger()
        val reported = page()

        val askers =
            List(2) {
                thread {
                    checks.forEachIndexed { position, check ->
                        arrivals.incrementAndGet()
                        var turns = 0
                        while (arrivals.get() < 2 * (position + 1)) {
                            turns += 1
                            if (turns % TURNS_BEFORE_YIELD == 0) {
                                Thread.yield()
                            }
                        }
                        if (runCatching { check.checkPage(reported, journal) }.isSuccess) {
                            verdicts.incrementAndGet(position)
                        }
                    }
                }
            }
        askers.forEach { asker -> asker.join() }

        assertEquals(0, checks.indices.count { position -> verdicts.get(position) != 1 })
    }

    @Test
    fun `passes a journal exception on and takes no further page`() {
        val reported = page(partial = listOf(partial(1)))
        val unreadable =
            listOf(
                PermissiveJournal(isCountReadable = false),
                PermissiveJournal(areEntriesReadable = false),
            )

        unreadable.forEach { failing ->
            val check = ResumeReportCheck()
            val thrown = assertFailsWith<UnreadableJournal> { check.checkPage(reported, failing) }

            assertSame(failing.failure, thrown)
            assertFailsWith<IllegalStateException> { check.checkPage(reported, journal) }
        }
    }

    @Test
    fun `refuses a page that breaks a rule of its own message before the journal is asked`() {
        val broken = brokenPages()

        val accepted =
            broken.indices.filter { position ->
                ResumeReportCheck().checkPage(broken[position], journal) != ResumePageVerdict.Malformed
            }

        assertEquals(emptyList(), accepted)
        assertEquals(emptyList(), journal.lookedUpEntries)
    }

    @Test
    fun `refuses a restart count above the limit, also when the journal has the same`() {
        val reported = page(partial = listOf(partial(1, restarts = 4)))

        val verdict = ResumeReportCheck().checkPage(reported, PermissiveJournal(restartCount = 4))

        assertEquals(ResumePageVerdict.Malformed, verdict)
    }

    @Test
    fun `orders the pages by the lowest and the highest element of each kind`() {
        val firstPages = pagesOfEachKind(1, 5, isComplete = false)
        val below = pagesOfEachKind(3, isComplete = true)
        val straddling = pagesOfEachKind(3, 8, isComplete = true)
        val above = pagesOfEachKind(6, 8, isComplete = true)

        firstPages.forEach { first ->
            (below + straddling).forEach { second ->
                assertEquals(ResumePageVerdict.Malformed, verdictAfter(first, second))
            }
            above.forEach { second -> assertIs<ResumePageVerdict.Completes>(verdictAfter(first, second)) }
        }
    }

    @Test
    fun `asks the journal once for each partial entry and expands no range`() {
        val restarted = PermissiveJournal(restartCount = 1)
        val entries = listOf(partial(9_000_000, restarts = 1), partial(9_000_001), partial(9_000_002, restarts = 1))
        val reported =
            page(
                completed = ranges(0L..4_000_000L),
                failed = ranges(4_000_001L..8_999_999L),
                partial = entries,
                count = ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER,
            )

        val allocated = allocatedBytesBy { ResumeReportCheck().checkPage(reported, PermissiveJournal(1)) }
        val verdict = ResumeReportCheck().checkPage(reported, restarted)

        assertEquals(listOf(9_000_000L, 9_000_001L, 9_000_002L), restarted.lookedUpEntries)
        val accepted = assertIs<ResumePageVerdict.Completes>(verdict).acceptedPage.resumeState
        assertEquals(listOf(entries[0], entries[2]), accepted.partialEntries)
        assertTrue(allocated < ALLOCATION_CEILING_BYTES, "allocated $allocated bytes")
    }

    private fun verdictAfter(
        firstPage: ResumeState,
        secondPage: ResumeState,
    ): ResumePageVerdict {
        val verdict = ResumeReportCheck().checkPage(firstPage, journal)
        return assertIs<ResumePageVerdict.Continues>(verdict).nextPageCheck.checkPage(secondPage, journal)
    }

    private fun pagesOfEachKind(
        vararg entryIndexes: Long,
        isComplete: Boolean,
    ): List<ResumeState> {
        val single = ranges(*entryIndexes.map { entryIndex -> entryIndex..entryIndex }.toTypedArray())
        return listOf(
            page(completed = single, isComplete = isComplete),
            page(failed = single, isComplete = isComplete),
            page(partial = entryIndexes.map { entryIndex -> partial(entryIndex) }, isComplete = isComplete),
        )
    }

    private fun brokenPages() =
        listOf(
            page(completed = ranges(0L..1L), failed = ranges(1L..2L)),
            page(completed = ranges(0L..1L, 4L..COUNT)),
            page(failed = ranges(0L..1L, 4L..COUNT)),
            page(failed = ranges(2L..3L), partial = listOf(partial(1), partial(3))),
            page(partial = listOf(partial(1), partial(5), partial(2))),
            page(partial = listOf(partial(1), partial(2), partial(2))),
            page(partial = listOf(partial(1), partial(COUNT, chunks = ranges(0L..0L)))),
            page(partial = listOf(partial(1), partial(-1))),
            page(partial = listOf(partial(-1))),
            page(partial = listOf(partial(1, restarts = 4), partial(2))),
            page(partial = listOf(partial(1), partial(ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER))),
            page(count = -1),
            page(count = ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER + 1),
        )

    private class UnreadableJournal : Exception()

    private class PermissiveJournal(
        private val restartCount: Int = 0,
        private val isCountReadable: Boolean = true,
        private val areEntriesReadable: Boolean = true,
    ) : SenderJournalLookup {
        val lookedUpEntries = mutableListOf<Long>()
        val failure = UnreadableJournal()

        override fun listedEntryCount(): Long = if (isCountReadable) Long.MAX_VALUE else throw failure

        override fun journaledEntry(entryIndex: Long): JournaledEntry {
            if (!areEntriesReadable) {
                throw failure
            }
            lookedUpEntries.add(entryIndex)
            val shape = ManifestEntryShape.File(4 * ProtocolLimits.CHUNK_SIZE_BYTES)
            return JournaledEntry(shape, restartCount)
        }
    }

    private fun ranges(vararg bounds: LongRange) = bounds.map { bound -> IndexRange(bound.first, bound.last) }

    private fun partial(
        entryIndex: Long,
        restarts: Int = 0,
        chunks: List<IndexRange> = emptyList(),
    ) = PartialEntry
        .builder()
        .entryIndex(entryIndex)
        .restartCount(restarts)
        .verifiedChunkIndexRanges(requireNotNull(ChunkIndexRanges.of(chunks)))
        .build()

    private fun page(
        completed: List<IndexRange> = emptyList(),
        failed: List<IndexRange> = emptyList(),
        partial: List<PartialEntry> = emptyList(),
        count: Long = COUNT,
        isComplete: Boolean = true,
    ) = ResumeState
        .builder()
        .transferIdentifier(requireNotNull(TransferIdentifier.parse("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b")))
        .manifestEntryCount(count)
        .completedEntryIndexRanges(requireNotNull(EntryIndexRanges.of(completed)))
        .failedEntryIndexRanges(requireNotNull(EntryIndexRanges.of(failed)))
        .partialEntries(partial)
        .isResumeStateComplete(isComplete)
        .build()

    private companion object {
        const val COUNT = 10L
        const val SIMULTANEOUS_ATTEMPTS = 20_000
        const val TURNS_BEFORE_YIELD = 1_000
        const val ALLOCATION_CEILING_BYTES = 1_000_000L
    }
}
