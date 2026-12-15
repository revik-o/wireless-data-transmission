package com.revik.wdt.spike.s3.wire

import java.nio.ByteBuffer

class ChunkHeader(val chunkIndex: Long, val chunkLength: Int) {
    fun encode(): ByteArray =
        ByteBuffer.allocate(SpikeContract.CHUNK_HEADER_BYTES)
            .putLong(chunkIndex)
            .putInt(chunkLength)
            .array()

    companion object {
        fun decode(bytes: ByteArray): ChunkHeader {
            if (bytes.size != SpikeContract.CHUNK_HEADER_BYTES) {
                throw SpikeProtocolException("chunk header has ${bytes.size} bytes")
            }
            val buffer = ByteBuffer.wrap(bytes)
            val chunkIndex = buffer.getLong()
            val chunkLength = buffer.getInt()
            if (chunkLength < 0) {
                throw SpikeProtocolException("chunk length out of range")
            }
            return ChunkHeader(chunkIndex, chunkLength)
        }
    }
}
