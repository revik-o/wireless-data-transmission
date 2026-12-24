package com.revik.wdt.protocol.resume

import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.transfer.IndexRange

class JournaledEntry(
    val shape: ManifestEntryShape,
    val restartCount: Int,
) {
    internal fun hasAllChunksOf(chunkIndexRanges: List<IndexRange>): Boolean {
        val chunkCount = (shape as? ManifestEntryShape.File)?.chunkCount ?: 0
        return chunkIndexRanges.isEmpty() || chunkIndexRanges.last().last < chunkCount
    }
}
