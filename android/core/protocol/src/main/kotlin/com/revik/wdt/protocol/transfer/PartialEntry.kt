package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class PartialEntry private constructor(
    val entryIndex: Long,
    val restartCount: Int,
    val verifiedChunkIndexRanges: List<IndexRange>,
) {
    internal fun toJson() =
        MemberWriter()
            .integer("entryIndex", entryIndex)
            .integer("restartCount", restartCount.toLong())
            .indexRanges("verifiedChunkIndexRanges", verifiedChunkIndexRanges)
            .build()

    class Builder {
        private var entryIndex: Long? = null
        private var restartCount: Int? = null
        private var verifiedChunkIndexRanges: List<IndexRange>? = null

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun restartCount(restartCount: Int) = apply { this.restartCount = restartCount }

        fun verifiedChunkIndexRanges(verifiedChunkIndexRanges: List<IndexRange>) =
            apply { this.verifiedChunkIndexRanges = verifiedChunkIndexRanges.toList() }

        fun build() =
            PartialEntry(
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                restartCount = requireNotNull(restartCount) { "restartCount is required" },
                verifiedChunkIndexRanges =
                    requireNotNull(verifiedChunkIndexRanges) { "verifiedChunkIndexRanges is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): PartialEntry {
            val restarts = 0L..ProtocolLimits.MAXIMUM_ENTRY_RESTARTS
            return builder()
                .entryIndex(members.integer("entryIndex"))
                .restartCount(members.integer("restartCount", restarts).toInt())
                .verifiedChunkIndexRanges(members.indexRanges("verifiedChunkIndexRanges", 0..Int.MAX_VALUE))
                .build()
        }
    }
}
