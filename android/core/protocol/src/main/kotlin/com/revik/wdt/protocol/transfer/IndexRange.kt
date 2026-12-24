package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.json.JsonValue
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.array

data class IndexRange(
    val first: Long,
    val last: Long,
)

internal fun MemberReader.indexRanges(
    name: String,
    maximumIndex: Long,
): List<IndexRange> {
    val ranges =
        array(name, 0..Int.MAX_VALUE).map { element ->
            val bounds = (element as? JsonValue.JsonArray)?.elements ?: refuse()
            refuseUnless(bounds.size == 2)
            val (first, last) = bounds.map { bound -> (bound as? JsonValue.JsonInteger)?.number ?: refuse() }
            refuseUnless(first <= last && last <= maximumIndex)
            IndexRange(first, last)
        }
    refuseUnless(ranges.zipWithNext().all { (previous, next) -> previous.last + 1 < next.first })
    return ranges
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
