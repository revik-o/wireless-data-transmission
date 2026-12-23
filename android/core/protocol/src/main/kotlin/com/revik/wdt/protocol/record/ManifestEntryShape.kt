package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.ProtocolLimits

sealed interface ManifestEntryShape {
    class File(
        val sizeBytes: Long,
    ) : ManifestEntryShape {
        init {
            require(sizeBytes in 0..ProtocolLimits.MAXIMUM_JSON_INTEGER) { "sizeBytes is outside 0 to 2^53 - 1" }
        }

        val chunkCount: Long
            get() = maxOf(1L, (sizeBytes + ProtocolLimits.CHUNK_SIZE_BYTES - 1) / ProtocolLimits.CHUNK_SIZE_BYTES)

        fun chunkLength(chunkIndex: Long): Long =
            minOf(ProtocolLimits.CHUNK_SIZE_BYTES, sizeBytes - chunkIndex * ProtocolLimits.CHUNK_SIZE_BYTES)
    }

    data object Directory : ManifestEntryShape
}
