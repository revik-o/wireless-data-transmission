package com.revik.wdt.spike.s3.wire

import java.nio.ByteBuffer

class SessionHeader private constructor(
    val totalBytes: Long,
    val chunkBytes: Int,
    val streamCount: Int,
    val streamIndex: Int,
    val batchChunks: Long,
    val flushMode: FlushMode,
) {
    val chunkCount: Long
        get() = (totalBytes + chunkBytes - 1) / chunkBytes

    val streamChunkCount: Long
        get() =
            if (chunkCount <= streamIndex) {
                0
            } else {
                (chunkCount - streamIndex + streamCount - 1) / streamCount
            }

    fun encode(): ByteArray =
        ByteBuffer.allocate(SpikeContract.SESSION_HEADER_BYTES)
            .putLong(totalBytes)
            .putInt(chunkBytes)
            .putShort(streamCount.toShort())
            .putShort(streamIndex.toShort())
            .putInt(batchChunks.toInt())
            .putInt(flushMode.wireValue)
            .array()

    fun sameSessionAs(other: SessionHeader): Boolean =
        totalBytes == other.totalBytes &&
            chunkBytes == other.chunkBytes &&
            streamCount == other.streamCount &&
            batchChunks == other.batchChunks &&
            flushMode == other.flushMode

    fun chunkOffset(chunkIndex: Long): Long = chunkIndex * chunkBytes

    fun chunkLength(chunkIndex: Long): Int = minOf(totalBytes - chunkOffset(chunkIndex), chunkBytes.toLong()).toInt()

    fun streamChunkIndex(position: Long): Long = streamIndex + position * streamCount

    fun isBatchBoundary(position: Long): Boolean {
        val processed = position + 1
        return processed % batchChunks == 0L || processed == streamChunkCount
    }

    fun batchLastPosition(batchNumber: Long): Long = minOf((batchNumber + 1) * batchChunks, streamChunkCount) - 1

    class Builder {
        private var totalBytes: Long? = null
        private var chunkBytes: Int? = null
        private var streamCount: Int? = null
        private var streamIndex = 0
        private var batchChunks: Long? = null
        private var flushMode: FlushMode? = null

        fun totalBytes(totalBytes: Long) = apply { this.totalBytes = totalBytes }

        fun chunkBytes(chunkBytes: Int) = apply { this.chunkBytes = chunkBytes }

        fun streamCount(streamCount: Int) = apply { this.streamCount = streamCount }

        fun streamIndex(streamIndex: Int) = apply { this.streamIndex = streamIndex }

        fun batchChunks(batchChunks: Long) = apply { this.batchChunks = batchChunks }

        fun flushMode(flushMode: FlushMode) = apply { this.flushMode = flushMode }

        fun build(): SessionHeader {
            val header =
                SessionHeader(
                    totalBytes = requireNotNull(totalBytes) { "totalBytes is required" },
                    chunkBytes = requireNotNull(chunkBytes) { "chunkBytes is required" },
                    streamCount = requireNotNull(streamCount) { "streamCount is required" },
                    streamIndex = streamIndex,
                    batchChunks = requireNotNull(batchChunks) { "batchChunks is required" },
                    flushMode = requireNotNull(flushMode) { "flushMode is required" },
                )
            header.validate()
            return header
        }
    }

    private fun validate() {
        val reason =
            when {
                chunkBytes <= 0 || chunkBytes > SpikeContract.MAXIMUM_CHUNK_BYTES -> "chunk size out of range"
                streamCount <= 0 || streamCount > SpikeContract.MAXIMUM_STREAM_COUNT -> "stream count out of range"
                streamIndex < 0 || streamIndex >= streamCount -> "stream index out of range"
                batchChunks <= 0 -> "batch size must be at least one chunk"
                totalBytes < 0 -> "total size out of range"
                else -> null
            }
        if (reason != null) {
            throw SpikeProtocolException("invalid session header: $reason")
        }
    }

    companion object {
        private const val UNSIGNED_INT_MASK = 0xFFFF_FFFFL
        private const val UNSIGNED_SHORT_MASK = 0xFFFF

        fun builder() = Builder()

        fun decode(bytes: ByteArray): SessionHeader {
            if (bytes.size != SpikeContract.SESSION_HEADER_BYTES) {
                throw SpikeProtocolException("session header has ${bytes.size} bytes")
            }
            val buffer = ByteBuffer.wrap(bytes)
            val totalBytes = buffer.getLong()
            val chunkBytes = buffer.getInt().toLong() and UNSIGNED_INT_MASK
            val streamCount = buffer.getShort().toInt() and UNSIGNED_SHORT_MASK
            val streamIndex = buffer.getShort().toInt() and UNSIGNED_SHORT_MASK
            val batchChunks = buffer.getInt().toLong() and UNSIGNED_INT_MASK
            val flushMode = FlushMode.fromWireValue(buffer.getInt().toLong() and UNSIGNED_INT_MASK)
            if (chunkBytes > SpikeContract.MAXIMUM_CHUNK_BYTES) {
                throw SpikeProtocolException("invalid session header: chunk size out of range")
            }
            return builder()
                .totalBytes(totalBytes)
                .chunkBytes(chunkBytes.toInt())
                .streamCount(streamCount)
                .streamIndex(streamIndex)
                .batchChunks(batchChunks)
                .flushMode(flushMode)
                .build()
        }
    }
}
