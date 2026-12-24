package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.clipboard.ClipboardContent
import com.revik.wdt.protocol.clipboard.ClipboardFileItem
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.transfer.Blake3Digest
import com.revik.wdt.protocol.transfer.ChunkRejectionReason
import com.revik.wdt.protocol.transfer.EntryEnd
import com.revik.wdt.protocol.transfer.EntryUnavailableReason
import com.revik.wdt.protocol.transfer.ItemKind
import com.revik.wdt.protocol.transfer.PathComponent
import com.revik.wdt.protocol.transfer.RestartReason
import kotlin.test.Test

class EntryBuilderTest {
    private val identifier = requireNotNull(TransferIdentifier.parse(SAMPLE_IDENTIFIER))

    @Test
    fun `does not build a rejection or an unavailable entry without a required field`() {
        assertRequiresEach(
            ChunkRejection::builder,
            ChunkRejection.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "entryIndex" to { builder -> builder.entryIndex(0) },
            "chunkIndex" to { builder -> builder.chunkIndex(0) },
            "reason" to { builder -> builder.reason(ChunkRejectionReason.WRITE_FAILED) },
        )
        assertRequiresEach(
            EntryUnavailable::builder,
            EntryUnavailable.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "entryIndex" to { builder -> builder.entryIndex(0) },
            "reason" to { builder -> builder.reason(EntryUnavailableReason.SOURCE_DELETED) },
        )
    }

    @Test
    fun `does not build a restart or a restart request without a required field`() {
        assertRequiresEach(
            EntryRestart::builder,
            EntryRestart.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "entryIndex" to { builder -> builder.entryIndex(0) },
            "reason" to { builder -> builder.reason(RestartReason.SOURCE_CHANGED) },
            "restartCount" to { builder -> builder.restartCount(1) },
            "sizeBytes" to { builder -> builder.sizeBytes(1) },
            "modifiedAtEpochMilliseconds" to { builder -> builder.modifiedAtEpochMilliseconds(1) },
        )
        assertRequiresEach(
            EntryRestartRequest::builder,
            EntryRestartRequest.Builder::build,
            "transferIdentifier" to { builder -> builder.transferIdentifier(identifier) },
            "entryIndex" to { builder -> builder.entryIndex(0) },
            "reason" to { builder -> builder.reason(RestartReason.SOURCE_CHANGED) },
            "restartCount" to { builder -> builder.restartCount(0) },
        )
    }

    @Test
    fun `does not build an entry end without a required field`() {
        assertRequiresEach(
            EntryEnd::builder,
            EntryEnd.Builder::build,
            "entryIndex" to { builder -> builder.entryIndex(0) },
            "file" to { builder -> builder.file(ManifestEntryShape.File(1)) },
            "entryDigest" to { builder -> builder.entryDigest(requireNotNull(Blake3Digest.parse(digest))) },
        )
    }

    @Test
    fun `does not build a clipboard item or a file item without a required field`() {
        assertRequiresEach(
            ClipboardItem::builder,
            ClipboardItem.Builder::build,
            "clipboardItemIdentifier" to { builder ->
                builder.clipboardItemIdentifier(requireNotNull(UniqueIdentifier.parse(SAMPLE_IDENTIFIER)))
            },
            "content" to { builder -> builder.content(ClipboardContent.Text("t")) },
            "createdAtEpochMilliseconds" to { builder -> builder.createdAtEpochMilliseconds(1) },
            "sourceDeviceName" to { builder -> builder.sourceDeviceName("N") },
        )
        assertRequiresEach(
            ClipboardFileItem::builder,
            ClipboardFileItem.Builder::build,
            "displayName" to { builder -> builder.displayName(requireNotNull(PathComponent.parse("a"))) },
            "itemKind" to { builder -> builder.itemKind(ItemKind.FOLDER) },
        )
    }
}
