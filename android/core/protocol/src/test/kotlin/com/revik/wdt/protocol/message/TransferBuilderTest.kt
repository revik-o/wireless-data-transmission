package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.transfer.ChunkIndexRanges
import com.revik.wdt.protocol.transfer.ClipboardContentKind
import com.revik.wdt.protocol.transfer.EntryIndexRanges
import com.revik.wdt.protocol.transfer.IndexRange
import com.revik.wdt.protocol.transfer.ItemKind
import com.revik.wdt.protocol.transfer.ManifestEntry
import com.revik.wdt.protocol.transfer.OfferItem
import com.revik.wdt.protocol.transfer.OfferedContent
import com.revik.wdt.protocol.transfer.PartialEntry
import com.revik.wdt.protocol.transfer.PathComponent
import com.revik.wdt.protocol.transfer.TransferDecisionKind
import com.revik.wdt.protocol.transfer.UncheckedRelativePath
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotNull

class TransferBuilderTest {
    private val identifier = requireNotNull(TransferIdentifier.parse(SAMPLE_IDENTIFIER))
    private val item =
        OfferItem
            .builder()
            .itemIndex(0)
            .displayName(requireNotNull(PathComponent.parse("a")))
            .itemKind(ItemKind.FILE)
            .build()
    private val content =
        OfferedContent
            .builder()
            .itemCount(1)
            .items(listOf(item))
            .build()
    private val manifestEntry =
        ManifestEntry
            .builder()
            .entryIndex(0)
            .itemIndex(0)
            .relativePath(UncheckedRelativePath("a"))
            .shape(ManifestEntryShape.Directory)
            .modifiedAtEpochMilliseconds(1)
            .build()

    @Test
    fun `does not build an offer or its parts without a required field`() {
        assertRequiresEach(
            TransferOffer::builder,
            TransferOffer.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "title" to { builder -> builder.title("t") },
            "content" to { builder -> builder.content(content) },
            "isManifestStreaming" to { builder -> builder.isManifestStreaming(false) },
            "clipboardContentKind" to { builder -> builder.clipboardContentKind(ClipboardContentKind.NONE) },
            "sentAtEpochMilliseconds" to { builder -> builder.sentAtEpochMilliseconds(1) },
        )
        assertRequiresEach(
            OfferedContent::builder,
            OfferedContent.Builder::build,
            "itemCount" to { builder -> builder.itemCount(1) },
            "items" to { builder -> builder.items(listOf(item)) },
        )
        assertRequiresEach(
            OfferItem::builder,
            OfferItem.Builder::build,
            "itemIndex" to { builder -> builder.itemIndex(0) },
            "displayName" to { builder -> builder.displayName(item.displayName) },
            "itemKind" to { builder -> builder.itemKind(ItemKind.FOLDER) },
        )
    }

    @Test
    fun `does not build a decision or a completion without a required field`() {
        assertRequiresEach(
            TransferDecision::builder,
            TransferDecision.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "decision" to { builder -> builder.decision(TransferDecisionKind.ACCEPTED) },
            "receiverTrustsOfferSender" to { builder -> builder.receiverTrustsOfferSender(false) },
            "maximumParallelStreams" to { builder -> builder.maximumParallelStreams(1) },
        )
        assertRequiresEach(
            TransferCompleted::builder,
            TransferCompleted.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "verifiedEntryCount" to { builder -> builder.verifiedEntryCount(1) },
            "failedEntryCount" to { builder -> builder.failedEntryCount(1) },
            "receivedBytes" to { builder -> builder.receivedBytes(1) },
        )
    }

    @Test
    fun `does not build a manifest batch or a manifest entry without a required field`() {
        assertRequiresEach(
            ManifestBatch::builder,
            ManifestBatch.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "entries" to { builder -> builder.entries(listOf(manifestEntry)) },
            "isManifestComplete" to { builder -> builder.isManifestComplete(true) },
        )
        assertRequiresEach(
            ManifestEntry::builder,
            ManifestEntry.Builder::build,
            "entryIndex" to { builder -> builder.entryIndex(0) },
            "itemIndex" to { builder -> builder.itemIndex(0) },
            "relativePath" to { builder -> builder.relativePath(UncheckedRelativePath("a")) },
            "shape" to { builder -> builder.shape(ManifestEntryShape.Directory) },
            "modifiedAtEpochMilliseconds" to { builder -> builder.modifiedAtEpochMilliseconds(1) },
        )
    }

    @Test
    fun `does not build a resume state or a partial entry without a required field`() {
        assertRequiresEach(
            ResumeState::builder,
            ResumeState.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "manifestEntryCount" to { builder -> builder.manifestEntryCount(1) },
            "completedEntryIndexRanges" to { builder -> builder.completedEntryIndexRanges(entries()) },
            "failedEntryIndexRanges" to { builder -> builder.failedEntryIndexRanges(entries()) },
            "partialEntries" to { builder -> builder.partialEntries(emptyList()) },
            "isResumeStateComplete" to { builder -> builder.isResumeStateComplete(true) },
        )
        assertRequiresEach(
            PartialEntry::builder,
            PartialEntry.Builder::build,
            "entryIndex" to { builder -> builder.entryIndex(0) },
            "restartCount" to { builder -> builder.restartCount(0) },
            "verifiedChunkIndexRanges" to { builder -> builder.verifiedChunkIndexRanges(chunks()) },
        )
    }

    @Test
    fun `keeps its own copy of the lists of an offer and of a manifest batch`() {
        val items = mutableListOf(item)
        val entries = mutableListOf(manifestEntry)
        val offered =
            OfferedContent
                .builder()
                .itemCount(1)
                .items(items)
                .build()
        val batch =
            ManifestBatch
                .builder()
                .transferIdentifier(identifier)
                .entries(entries)
                .isManifestComplete(true)
                .build()

        items.clear()
        entries.clear()

        assertEquals(listOf(1, 1), listOf(offered.items.size, batch.entries.size))
    }

    @Test
    fun `keeps its own copy of the lists of a resume state and of a partial entry`() {
        val completed = mutableListOf(IndexRange(0, 0))
        val failed = mutableListOf(IndexRange(2, 2))
        val chunks = mutableListOf(IndexRange(4, 4))
        val partialEntry = partialEntryWith(chunks)
        val partialEntries = mutableListOf(partialEntry)
        val state =
            ResumeState
                .builder()
                .transferIdentifier(identifier)
                .manifestEntryCount(5)
                .completedEntryIndexRanges(entries(completed))
                .failedEntryIndexRanges(entries(failed))
                .partialEntries(partialEntries)
                .isResumeStateComplete(true)
                .build()

        listOf(completed, failed, chunks, partialEntries).forEach { given -> given.clear() }

        val kept =
            listOf(
                state.completedEntryIndexRanges.ranges,
                state.failedEntryIndexRanges.ranges,
                partialEntry.verifiedChunkIndexRanges.ranges,
                state.partialEntries,
            )
        assertEquals(List(4) { 1 }, kept.map { list -> list.size })
    }

    private fun partialEntryWith(chunks: List<IndexRange>) =
        PartialEntry
            .builder()
            .entryIndex(4)
            .restartCount(0)
            .verifiedChunkIndexRanges(chunks(chunks))
            .build()

    private fun entries(ranges: List<IndexRange> = emptyList()) = requireNotNull(EntryIndexRanges.of(ranges))

    private fun chunks(ranges: List<IndexRange> = emptyList()) = requireNotNull(ChunkIndexRanges.of(ranges))
}

internal fun <B> assertRequiresEach(
    newBuilder: () -> B,
    build: (B) -> Any,
    vararg setters: Pair<String, (B) -> Unit>,
) {
    fun builderWithout(missing: String?) =
        newBuilder().also { builder ->
            setters.filter { setter -> setter.first != missing }.forEach { setter -> setter.second(builder) }
        }
    assertNotNull(build(builderWithout(null)))

    setters.map { setter -> setter.first }.forEach { name ->
        val failure = assertFailsWith<IllegalArgumentException> { build(builderWithout(name)) }
        assertEquals("$name is required", failure.message)
    }
}
