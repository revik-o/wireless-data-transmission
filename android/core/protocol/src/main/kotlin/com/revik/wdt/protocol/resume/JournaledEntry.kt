package com.revik.wdt.protocol.resume

import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.transfer.ChunkIndexRanges

class JournaledEntry(
    val shape: ManifestEntryShape,
    val restartCount: Int,
) {
    internal fun hasAllChunksOf(chunkIndexRanges: ChunkIndexRanges): Boolean {
        val chunkCount = (shape as? ManifestEntryShape.File)?.chunkCount ?: 0
        val ranges = chunkIndexRanges.ranges
        return ranges.isEmpty() || ranges.last().last < chunkCount
    }
}
