package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.clipboard.ClipboardContent
import com.revik.wdt.protocol.clipboard.ClipboardFileItem
import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.transfer.Blake3Digest
import com.revik.wdt.protocol.transfer.ChunkAcknowledgement
import com.revik.wdt.protocol.transfer.ChunkIndexRanges
import com.revik.wdt.protocol.transfer.EntryCompletion
import com.revik.wdt.protocol.transfer.EntryEnd
import com.revik.wdt.protocol.transfer.EntryOutcome
import com.revik.wdt.protocol.transfer.IndexRange
import com.revik.wdt.protocol.transfer.ItemKind
import com.revik.wdt.protocol.transfer.PathComponent
import com.revik.wdt.protocol.transfer.SavedRelativePath
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse

class EntryBehaviourTest {
    private val transferIdentifier = requireNotNull(TransferIdentifier.parse(SAMPLE_IDENTIFIER))
    private val itemIdentifier = requireNotNull(UniqueIdentifier.parse(SAMPLE_IDENTIFIER))
    private val fileItem =
        ClipboardFileItem
            .builder()
            .displayName(requireNotNull(PathComponent.parse("Secret File")))
            .itemKind(ItemKind.FILE)
            .sizeBytes(1)
            .build()

    @Test
    fun `refuses to send a local message that breaks a rule`() {
        val folderWithSize =
            ClipboardFileItem
                .builder()
                .displayName(fileItem.displayName)
                .itemKind(ItemKind.FOLDER)
                .sizeBytes(1)
                .build()
        val broken =
            listOf(
                EntryEndBatch(transferIdentifier, emptyList()),
                completionOf(EntryOutcome.Failed(ErrorCode.BUSY)),
                item(ClipboardContent.Text("")),
                item(ClipboardContent.Files(1, listOf(fileItem, fileItem))),
                item(ClipboardContent.Files(1, listOf(folderWithSize))),
            )

        broken.forEach { message ->
            assertFailsWith<EncodingException> { ControlMessageEncoder.encode(message) }
        }
    }

    @Test
    fun `keeps its own copy of each list`() {
        val ranges = mutableListOf(IndexRange(0, 0))
        val checked = requireNotNull(ChunkIndexRanges.of(ranges))
        val acknowledged = mutableListOf(ChunkAcknowledgement(0, checked))
        val ended = mutableListOf(end())
        val completed = mutableListOf(EntryCompletion(0, EntryOutcome.Verified(null)))
        val listed = mutableListOf(fileItem)
        val acknowledgementBatch = ChunkAcknowledgementBatch(transferIdentifier, acknowledged)
        val endBatch = EntryEndBatch(transferIdentifier, ended)
        val completionBatch = EntryCompletionBatch(transferIdentifier, completed)
        val content = ClipboardContent.Files(1, listed)

        listOf(ranges, acknowledged, ended, completed, listed).forEach { given -> given.clear() }

        val kept =
            listOf(
                checked.ranges,
                acknowledgementBatch.acknowledgements,
                endBatch.entries,
                completionBatch.entries,
                content.fileItems,
            )
        assertEquals(List(5) { 1 }, kept.map { list -> list.size })
    }

    @Test
    fun `never shows clipboard contents, names or paths in a text or an exception`() {
        val savedPath = requireNotNull(SavedRelativePath.parse("Secret Folder"))
        val messages =
            listOf(
                item(ClipboardContent.Text("Secret Text")),
                item(ClipboardContent.Link("https://Secret")),
                item(ClipboardContent.Files(2, listOf(fileItem))),
                completionOf(EntryOutcome.Verified(savedPath)),
            )
        val refused =
            assertFailsWith<EncodingException> {
                ControlMessageEncoder.encode(item(ClipboardContent.Files(0, listOf(fileItem))))
            }
        val decoded = messages.map { message -> ControlMessageDecoder.decode(ControlMessageEncoder.encode(message)) }
        val brokenBody = clipboard(content = """"text":"Secret Text","fileItemCount":1""")

        val shown =
            listOf(
                messages,
                decoded,
                messages.filterIsInstance<ClipboardItem>().map { message -> message.content },
                listOf(fileItem, fileItem.displayName, savedPath, refused.stackTraceToString()),
                listOf(ControlMessageDecoder.decode(brokenBody.encodeToByteArray())),
            ).toString()

        assertFalse("Secret" in shown, shown)
    }

    @Test
    fun `shows only the type name of a digest`() {
        assertEquals("Blake3Digest", requireNotNull(Blake3Digest.parse(digest)).toString())
    }

    private fun end() =
        EntryEnd
            .builder()
            .entryIndex(0)
            .file(ManifestEntryShape.File(1))
            .entryDigest(requireNotNull(Blake3Digest.parse(digest)))
            .build()

    private fun completionOf(outcome: EntryOutcome) =
        EntryCompletionBatch(transferIdentifier, listOf(EntryCompletion(0, outcome)))

    private fun item(content: ClipboardContent) =
        ClipboardItem
            .builder()
            .clipboardItemIdentifier(itemIdentifier)
            .content(content)
            .createdAtEpochMilliseconds(1)
            .sourceDeviceName("Secret Phone")
            .build()
}
