package com.revik.wdt.spike.s3.wire

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class SessionHeaderTest {
    private fun header(totalBytes: Long, chunkBytes: Int, streamCount: Int, streamIndex: Int, batchChunks: Long = 8) =
        SessionHeader.builder()
            .totalBytes(totalBytes)
            .chunkBytes(chunkBytes)
            .streamCount(streamCount)
            .streamIndex(streamIndex)
            .batchChunks(batchChunks)
            .flushMode(FlushMode.BATCH)
            .build()

    @Test
    fun encodesEveryFieldBigEndianInTwentyFourBytes() {
        val encoded =
            SessionHeader.builder()
                .totalBytes(0x0102_0304_0506_0708)
                .chunkBytes(0x0090_A0B0)
                .streamCount(4)
                .streamIndex(3)
                .batchChunks(8)
                .flushMode(FlushMode.CHUNK)
                .build()
                .encode()

        assertContentEquals(
            byteArrayOf(1, 2, 3, 4, 5, 6, 7, 8, 0, 0x90.toByte(), 0xA0.toByte(), 0xB0.toByte(), 0, 4, 0, 3, 0, 0, 0, 8, 0, 0, 0, 1),
            encoded,
        )
    }

    @Test
    fun decodesWhatItEncodes() {
        val original = header(1L shl 30, 4 shl 20, 2, 1)

        val decoded = SessionHeader.decode(original.encode())

        assertContentEquals(original.encode(), decoded.encode())
        assertEquals(1, decoded.streamIndex)
    }

    @Test
    fun rejectsOutOfRangeFields() {
        val valid = header(1024, 1024, 2, 0).encode()
        fun corrupted(offset: Int, value: Byte) = valid.copyOf().also { bytes -> bytes[offset] = value }

        assertFailsWith<SpikeProtocolException> { SessionHeader.decode(corrupted(11, 0).also { bytes -> bytes[10] = 0; bytes[9] = 0; bytes[8] = 0 }) }
        assertFailsWith<SpikeProtocolException> { SessionHeader.decode(corrupted(8, 0x7F)) }
        assertFailsWith<SpikeProtocolException> { SessionHeader.decode(corrupted(15, 2)) }
        assertFailsWith<SpikeProtocolException> { SessionHeader.decode(corrupted(19, 0)) }
        assertFailsWith<SpikeProtocolException> { SessionHeader.decode(corrupted(23, 3)) }
        assertFailsWith<SpikeProtocolException> { SessionHeader.decode(valid.copyOf(23)) }
    }

    @Test
    fun assignsChunksToStreamsByModulo() {
        val streamZero = header(10L * 1024, 1024, 4, 0)
        val streamThree = header(10L * 1024, 1024, 4, 3)

        assertEquals(3, streamZero.streamChunkCount)
        assertEquals(2, streamThree.streamChunkCount)
        assertEquals(8, streamZero.streamChunkIndex(2))
        assertEquals(7, streamThree.streamChunkIndex(1))
    }

    @Test
    fun givesStreamsWithoutChunksAnEmptyRange() {
        assertEquals(0, header(1024, 1024, 4, 2).streamChunkCount)
    }

    @Test
    fun shortensTheLastChunk() {
        val lastChunk = header(2500, 1024, 1, 0)

        assertEquals(3, lastChunk.chunkCount)
        assertEquals(452, lastChunk.chunkLength(2))
        assertEquals(2048, lastChunk.chunkOffset(2))
    }

    @Test
    fun marksBatchBoundariesAndTheEndOfTheStream() {
        val stream = header(10L * 1024, 1024, 1, 0, batchChunks = 4)

        assertFalse(stream.isBatchBoundary(2))
        assertTrue(stream.isBatchBoundary(3))
        assertTrue(stream.isBatchBoundary(7))
        assertTrue(stream.isBatchBoundary(9))
        assertEquals(9, stream.batchLastPosition(2))
        assertEquals(3, stream.batchLastPosition(0))
    }

    @Test
    fun comparesSessionsIgnoringTheStreamIndex() {
        assertTrue(header(1024, 1024, 2, 0).sameSessionAs(header(1024, 1024, 2, 1)))
        assertFalse(header(1024, 1024, 2, 0).sameSessionAs(header(2048, 1024, 2, 1)))
    }
}
