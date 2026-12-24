package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.StrictJsonParser
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotNull
import kotlin.test.assertNull

class IndexRangeTest {
    @Test
    fun `holds the number of ranges within the given count, on both sides`() {
        assertEquals(listOf(IndexRange(0, 0)), read("[[0,0]]"))
        assertEquals(listOf(IndexRange(0, 0), IndexRange(2, 9)), read("[[0,0],[2,9]]"))
        assertFailsWith<ProtocolException> { read("[]") }
        assertFailsWith<ProtocolException> { read("[[0,0],[2,2],[4,4]]") }
    }

    @Test
    fun `builds a range list only from ordered ranges that neither overlap nor touch`() {
        val accepted = listOf(emptyList(), ranges(0L..0L, 2L..2L), ranges(3L..3L, 5L..9L))
        val refused =
            listOf(
                ranges(-1L..0L),
                ranges(3L..2L),
                ranges(0L..1L, 2L..3L),
                ranges(0L..4L, 4L..5L),
                ranges(5L..6L, 0L..1L),
                ranges(0L..0L, 9L..8L),
            )

        accepted.forEach { list ->
            assertEquals(list, EntryIndexRanges.of(list)?.ranges)
            assertEquals(list, ChunkIndexRanges.of(list)?.ranges)
        }
        refused.forEach { list ->
            assertNull(EntryIndexRanges.of(list), "$list")
            assertNull(ChunkIndexRanges.of(list), "$list")
        }
    }

    @Test
    fun `holds each kind of range list to its highest index`() {
        assertNotNull(EntryIndexRanges.of(ranges(0L..9_999_999L)))
        assertNull(EntryIndexRanges.of(ranges(0L..10_000_000L)))
        assertNotNull(ChunkIndexRanges.of(ranges(0L..1_073_741_823L)))
        assertNull(ChunkIndexRanges.of(ranges(0L..1_073_741_824L)))
    }

    private fun ranges(vararg bounds: LongRange) = bounds.map { bound -> IndexRange(bound.first, bound.last) }

    private fun read(ranges: String): List<IndexRange> {
        val body = """{"ranges":$ranges}"""
        val root = StrictJsonParser.parse(body.encodeToByteArray(), body.length).root
        return MemberReader(root.members, ProtocolFailure.MALFORMED_MESSAGE)
            .chunkIndexRanges("ranges", count = 1..2)
            .ranges
    }
}
