package com.revik.wdt.spike.s3.wire

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class ChunkHeaderAndWindowTest {
    @Test
    fun encodesChunkHeaderBigEndian() {
        val encoded = ChunkHeader(0x0102_0304_0506_0708, 0x0A0B0C0D).encode()

        assertContentEquals(byteArrayOf(1, 2, 3, 4, 5, 6, 7, 8, 0x0A, 0x0B, 0x0C, 0x0D), encoded)
        assertEquals(0x0A0B0C0D, ChunkHeader.decode(encoded).chunkLength)
    }

    @Test
    fun rejectsChunkHeaderOfWrongSize() {
        assertFailsWith<SpikeProtocolException> { ChunkHeader.decode(ByteArray(11)) }
    }

    @Test
    fun allowsTwoUnacknowledgedBatches() {
        val window = AcknowledgementWindow(2)
        window.recordBatchSent()
        assertFalse(window.isFull)
        window.recordBatchSent()
        assertTrue(window.isFull)
        assertEquals(0, window.nextAcknowledgedBatch)
        window.recordBatchAcknowledged()
        assertFalse(window.isFull)
        assertTrue(window.hasUnacknowledgedBatches)
        window.recordBatchAcknowledged()
        assertFalse(window.hasUnacknowledgedBatches)
    }
}
