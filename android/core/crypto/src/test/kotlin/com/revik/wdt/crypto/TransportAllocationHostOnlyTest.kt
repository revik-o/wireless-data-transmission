package com.revik.wdt.crypto

import com.sun.management.ThreadMXBean
import java.lang.management.ManagementFactory
import kotlin.test.Test
import kotlin.test.assertTrue

class TransportAllocationHostOnlyTest {
    @Test
    fun decryptingAllocatesLessThanOnePiece() {
        val threads = ManagementFactory.getThreadMXBean() as ThreadMXBean
        val receiver = receivingCipher()
        val frames = List(20) { index -> referenceCiphertext(patternOf(65_519), index.toULong()) }
        frames.take(19).forEach { frame -> receiver.decryptInPlace(frame, 0, frame.size) }

        val before = threads.currentThreadAllocatedBytes
        receiver.decryptInPlace(frames.last(), 0, frames.last().size)
        val allocated = threads.currentThreadAllocatedBytes - before

        assertTrue(allocated < 8_192, "allocated $allocated bytes")
    }
}
