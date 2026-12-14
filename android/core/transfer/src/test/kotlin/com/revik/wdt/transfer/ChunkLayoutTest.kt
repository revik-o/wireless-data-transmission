package com.revik.wdt.transfer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class ChunkLayoutTest {
    @Test
    fun `zero byte entry has exactly one chunk`() {
        assertEquals(1L, ChunkLayout.chunkCountFor(entrySizeBytes = 0L))
    }

    @Test
    fun `entry of exactly one chunk length has one chunk and one more byte makes two`() {
        assertEquals(1L, ChunkLayout.chunkCountFor(entrySizeBytes = ChunkLayout.CHUNK_LENGTH_BYTES))
        assertEquals(2L, ChunkLayout.chunkCountFor(entrySizeBytes = ChunkLayout.CHUNK_LENGTH_BYTES + 1))
    }

    @Test
    fun `chunk start offset from chunk index 512 no longer fits in 32 bits`() {
        val offsetBytes = ChunkLayout.chunkStartOffsetBytes(chunkIndex = 512L)

        assertEquals(4_294_967_296L, offsetBytes)
    }

    @Test
    fun `negative entry size is rejected`() {
        assertFailsWith<IllegalArgumentException> { ChunkLayout.chunkCountFor(entrySizeBytes = -1L) }
    }
}
