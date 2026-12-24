package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.StrictJsonParser
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class IndexRangeTest {
    @Test
    fun `holds the number of ranges within the given count, on both sides`() {
        assertEquals(listOf(IndexRange(0, 0)), read("[[0,0]]"))
        assertEquals(listOf(IndexRange(0, 0), IndexRange(2, 9)), read("[[0,0],[2,9]]"))
        assertFailsWith<ProtocolException> { read("[]") }
        assertFailsWith<ProtocolException> { read("[[0,0],[2,2],[4,4]]") }
    }

    private fun read(ranges: String): List<IndexRange> {
        val body = """{"ranges":$ranges}"""
        val root = StrictJsonParser.parse(body.encodeToByteArray(), body.length).root
        return MemberReader(root.members, ProtocolFailure.MALFORMED_MESSAGE)
            .indexRanges("ranges", count = 1..2)
    }
}
