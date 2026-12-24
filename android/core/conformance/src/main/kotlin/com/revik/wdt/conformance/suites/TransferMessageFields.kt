package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.EntryMessage
import com.revik.wdt.protocol.message.ManifestBatch
import com.revik.wdt.protocol.message.ResumeState
import com.revik.wdt.protocol.message.TransferCancel
import com.revik.wdt.protocol.message.TransferCompleted
import com.revik.wdt.protocol.message.TransferContinue
import com.revik.wdt.protocol.message.TransferDecision
import com.revik.wdt.protocol.message.TransferMessage
import com.revik.wdt.protocol.message.TransferOffer
import com.revik.wdt.protocol.message.TransferPause
import com.revik.wdt.protocol.message.TransferResumeRequest
import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.transfer.IndexRange
import com.revik.wdt.protocol.transfer.ManifestEntry
import com.revik.wdt.protocol.transfer.OfferItem
import com.revik.wdt.protocol.transfer.PartialEntry

internal fun transferFields(message: TransferMessage): Map<String, Any?> =
    present("transferIdentifier" to message.transferIdentifier.text) +
        when (message) {
            is TransferOffer -> offerFields(message)
            is TransferDecision -> decisionFields(message)
            is ManifestBatch -> manifestBatchFields(message)
            is ResumeState -> resumeStateFields(message)
            is TransferPause -> present("reason" to message.reason.wireName)
            is TransferCancel -> present("reason" to message.reason.wireName)
            is TransferCompleted -> completedFields(message)
            is TransferContinue, is TransferResumeRequest -> emptyMap()
            is EntryMessage -> entryMessageFields(message)
        }

private fun offerFields(message: TransferOffer): Map<String, Any?> =
    present(
        "title" to message.title,
        "itemCount" to message.content.itemCount,
        "items" to message.content.items.map { item -> offerItemFields(item) },
        "totalBytesEstimate" to message.content.totalBytesEstimate,
        "totalEntryCountEstimate" to message.content.totalEntryCountEstimate,
        "manifestStreaming" to message.isManifestStreaming,
        "clipboardContentKind" to message.clipboardContentKind.wireName,
        "sentAtEpochMilliseconds" to message.sentAtEpochMilliseconds,
    )

private fun offerItemFields(item: OfferItem): Map<String, Any?> =
    present(
        "itemIndex" to item.itemIndex,
        "displayName" to item.displayName.text,
        "itemKind" to item.itemKind.wireName,
        "sizeBytes" to item.sizeBytes,
        "entryCountEstimate" to item.entryCountEstimate,
    )

private fun decisionFields(message: TransferDecision): Map<String, Any?> =
    present(
        "decision" to message.decision.wireName,
        "trustSender" to message.receiverTrustsOfferSender,
        "maximumParallelStreams" to message.maximumParallelStreams.toLong(),
        "requiredBytes" to message.requiredBytes,
        "availableBytes" to message.availableBytes,
    )

private fun manifestBatchFields(message: ManifestBatch): Map<String, Any?> =
    present(
        "entries" to message.entries.map { entry -> manifestEntryFields(entry) },
        "manifestComplete" to message.isManifestComplete,
    )

private fun manifestEntryFields(entry: ManifestEntry): Map<String, Any?> {
    val file = entry.shape as? ManifestEntryShape.File
    return present(
        "entryIndex" to entry.entryIndex,
        "itemIndex" to entry.itemIndex,
        "relativePath" to entry.relativePath.uncheckedTextForDisplay(),
        "entryKind" to if (file == null) "directory" else "file",
        "sizeBytes" to (file?.sizeBytes ?: 0L),
        "modifiedAtEpochMilliseconds" to entry.modifiedAtEpochMilliseconds,
    )
}

private fun resumeStateFields(message: ResumeState): Map<String, Any?> =
    present(
        "manifestEntryCount" to message.manifestEntryCount,
        "completedEntryIndexRanges" to rangeLists(message.completedEntryIndexRanges.ranges),
        "failedEntryIndexRanges" to rangeLists(message.failedEntryIndexRanges.ranges),
        "partialEntries" to message.partialEntries.map { entry -> partialEntryFields(entry) },
        "resumeStateComplete" to message.isResumeStateComplete,
    )

private fun partialEntryFields(entry: PartialEntry): Map<String, Any?> =
    present(
        "entryIndex" to entry.entryIndex,
        "restartCount" to entry.restartCount.toLong(),
        "verifiedChunkIndexRanges" to rangeLists(entry.verifiedChunkIndexRanges.ranges),
    )

internal fun rangeLists(ranges: List<IndexRange>) = ranges.map { range -> listOf(range.first, range.last) }

private fun completedFields(message: TransferCompleted): Map<String, Any?> =
    present(
        "verifiedEntryCount" to message.verifiedEntryCount,
        "failedEntryCount" to message.failedEntryCount,
        "receivedBytes" to message.receivedBytes,
    )
