package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.ChunkAcknowledgementBatch
import com.revik.wdt.protocol.message.ChunkRejection
import com.revik.wdt.protocol.message.EntryCompletionBatch
import com.revik.wdt.protocol.message.EntryEndBatch
import com.revik.wdt.protocol.message.EntryMessage
import com.revik.wdt.protocol.message.EntryRestart
import com.revik.wdt.protocol.message.EntryRestartRequest
import com.revik.wdt.protocol.message.EntryUnavailable
import com.revik.wdt.protocol.transfer.ChunkAcknowledgement
import com.revik.wdt.protocol.transfer.EntryCompletion
import com.revik.wdt.protocol.transfer.EntryEnd
import com.revik.wdt.protocol.transfer.EntryOutcome

internal fun entryMessageFields(message: EntryMessage): Map<String, Any?> =
    when (message) {
        is ChunkAcknowledgementBatch -> acknowledgementBatchFields(message)
        is EntryEndBatch -> present("entries" to message.entries.map { entry -> entryEndFields(entry) })
        is EntryCompletionBatch -> present("entries" to message.entries.map { entry -> completionFields(entry) })
        is ChunkRejection -> rejectionFields(message)
        is EntryRestart -> restartFields(message)
        is EntryRestartRequest -> restartRequestFields(message)
        is EntryUnavailable -> unavailableFields(message)
    }

private fun rejectionFields(message: ChunkRejection): Map<String, Any?> =
    present(
        "entryIndex" to message.entryIndex,
        "chunkIndex" to message.chunkIndex,
        "reason" to message.reason.wireName,
    )

private fun restartFields(message: EntryRestart): Map<String, Any?> =
    present(
        "entryIndex" to message.entryIndex,
        "reason" to message.reason.wireName,
        "restartCount" to message.restartCount.toLong(),
        "sizeBytes" to message.sizeBytes,
        "modifiedAtEpochMilliseconds" to message.modifiedAtEpochMilliseconds,
    )

private fun restartRequestFields(message: EntryRestartRequest): Map<String, Any?> =
    present(
        "entryIndex" to message.entryIndex,
        "reason" to message.reason.wireName,
        "restartCount" to message.restartCount.toLong(),
    )

private fun unavailableFields(message: EntryUnavailable): Map<String, Any?> =
    present("entryIndex" to message.entryIndex, "reason" to message.reason.wireName)

private fun acknowledgementBatchFields(message: ChunkAcknowledgementBatch): Map<String, Any?> =
    present("acknowledgements" to message.acknowledgements.map { element -> acknowledgementFields(element) })

private fun acknowledgementFields(acknowledgement: ChunkAcknowledgement): Map<String, Any?> =
    present(
        "entryIndex" to acknowledgement.entryIndex,
        "chunkIndexRanges" to rangeLists(acknowledgement.chunkIndexRanges.ranges),
    )

private fun entryEndFields(entry: EntryEnd): Map<String, Any?> =
    present(
        "entryIndex" to entry.entryIndex,
        "sizeBytes" to entry.file.sizeBytes,
        "chunkCount" to entry.file.chunkCount,
        "entryDigest" to entry.entryDigest.text,
    )

private fun completionFields(completion: EntryCompletion): Map<String, Any?> {
    val outcome = completion.outcome
    return present(
        "entryIndex" to completion.entryIndex,
        "outcome" to outcome.wireName,
        "errorCode" to (outcome as? EntryOutcome.Failed)?.errorCode?.wireName,
        "savedRelativePath" to (outcome as? EntryOutcome.Verified)?.savedRelativePath?.textForDisplay(),
    )
}
