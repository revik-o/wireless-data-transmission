package com.revik.wdt.protocol

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class AllocationMeterTest {
    @Test
    fun `measures the allocation of a known array`() {
        var lastArray = ByteArray(0)

        val allocatedBytes = allocatedBytesBy { lastArray = ByteArray(4_194_304) }

        assertEquals(4_194_304, lastArray.size)
        assertTrue(allocatedBytes >= 4_194_304, "allocated $allocatedBytes bytes")
    }
}
