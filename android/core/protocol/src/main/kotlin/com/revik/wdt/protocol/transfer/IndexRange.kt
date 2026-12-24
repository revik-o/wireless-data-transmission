package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.json.JsonValue
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.array

data class IndexRange(
    val first: Long,
    val last: Long,
)

internal fun List<IndexRange>.followsRangeListRules(maximumIndex: Long): Boolean =
    all { range -> range.first >= 0 && range.first <= range.last && range.last <= maximumIndex } &&
        zipWithNext().all { (previous, next) -> previous.last + 1 < next.first }

internal fun MemberReader.indexRanges(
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
