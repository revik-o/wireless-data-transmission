package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class ChunkAcknowledgement(
    val entryIndex: Long,
    val chunkIndexRanges: ChunkIndexRanges,
) {
    internal fun toJson() =
        MemberWriter()
            .integer("entryIndex", entryIndex)
            .indexRanges("chunkIndexRanges", chunkIndexRanges.ranges)
            .build()

    companion object {
        internal fun read(members: MemberReader): ChunkAcknowledgement {
            val rangeCounts = 1..ProtocolLimits.MAXIMUM_CHUNK_RANGES_PER_ACKNOWLEDGEMENT
            return ChunkAcknowledgement(members.entryIndex(), members.chunkIndexRanges("chunkIndexRanges", rangeCounts))
        }
    }
}
