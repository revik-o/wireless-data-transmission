package com.revik.wdt.transfer

object ChunkLayout {
    const val CHUNK_LENGTH_BYTES: Long = 8_388_608L

    fun chunkCountFor(entrySizeBytes: Long): Long {
        require(entrySizeBytes >= 0) { "entrySizeBytes must not be negative" }
        if (entrySizeBytes == 0L) return 1L
        return (entrySizeBytes + CHUNK_LENGTH_BYTES - 1) / CHUNK_LENGTH_BYTES
    }

    fun chunkStartOffsetBytes(chunkIndex: Long): Long = chunkIndex * CHUNK_LENGTH_BYTES
}
