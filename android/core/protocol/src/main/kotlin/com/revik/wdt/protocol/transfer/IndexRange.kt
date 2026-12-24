package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.JsonValue
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.array

data class IndexRange(
    val first: Long,
    val last: Long,
)

@JvmInline
value class EntryIndexRanges private constructor(
    val ranges: List<IndexRange>,
) {
    companion object {
        fun of(ranges: List<IndexRange>): EntryIndexRanges? =
            checkedRangeList(ranges, ProtocolLimits.MAXIMUM_ENTRY_INDEX)?.let { checked -> EntryIndexRanges(checked) }
    }
}

@JvmInline
value class ChunkIndexRanges private constructor(
    val ranges: List<IndexRange>,
) {
    companion object {
        fun of(ranges: List<IndexRange>): ChunkIndexRanges? =
            checkedRangeList(ranges, ProtocolLimits.MAXIMUM_CHUNK_INDEX)?.let { checked -> ChunkIndexRanges(checked) }
    }
}

private fun checkedRangeList(
    ranges: List<IndexRange>,
    maximumIndex: Long,
): List<IndexRange>? {
    val copied = ranges.toList()
    val followsRules =
        copied.all { range -> range.first >= 0 && range.first <= range.last && range.last <= maximumIndex } &&
            copied.zipWithNext().all { (previous, next) -> previous.last + 1 < next.first }
    return copied.takeIf { followsRules }
}

internal fun MemberReader.entryIndexRanges(name: String): EntryIndexRanges =
    EntryIndexRanges.of(indexPairs(name, 0..Int.MAX_VALUE)) ?: refuse()

internal fun MemberReader.chunkIndexRanges(
    name: String,
    count: IntRange,
): ChunkIndexRanges = ChunkIndexRanges.of(indexPairs(name, count)) ?: refuse()

private fun MemberReader.indexPairs(
    name: String,
    count: IntRange,
): List<IndexRange> =
    array(name, count).map { element ->
        val bounds = (element as? JsonValue.JsonArray)?.elements ?: refuse()
        refuseUnless(bounds.size == 2)
        val (first, last) = bounds.map { bound -> (bound as? JsonValue.JsonInteger)?.number ?: refuse() }
        IndexRange(first, last)
    }

internal fun MemberWriter.indexRanges(
    name: String,
    ranges: List<IndexRange>,
) = array(
    name,
    ranges.map { range ->
        JsonValue.JsonArray(listOf(JsonValue.JsonInteger(range.first), JsonValue.JsonInteger(range.last)))
    },
)
