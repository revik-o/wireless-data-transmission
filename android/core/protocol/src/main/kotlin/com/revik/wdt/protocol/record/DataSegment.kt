package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.ProtocolLimits

class DataSegment private constructor(
    override val entryIndex: Long,
    override val chunkIndex: Long,
    val segmentOffset: Long,
    val payload: ByteArray,
) : Record.ChunkRecord {
    val fileOffset: Long get() = chunkIndex * ProtocolLimits.CHUNK_SIZE_BYTES + segmentOffset

    class Builder {
        private var entryIndex: Long? = null
        private var chunkIndex: Long? = null
        private var segmentOffset: Long? = null
        private var payload: ByteArray? = null

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun chunkIndex(chunkIndex: Long) = apply { this.chunkIndex = chunkIndex }

        fun segmentOffset(segmentOffset: Long) = apply { this.segmentOffset = segmentOffset }

        fun payload(payload: ByteArray) = apply { this.payload = payload }

        fun build() =
            DataSegment(
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                chunkIndex = requireNotNull(chunkIndex) { "chunkIndex is required" },
                segmentOffset = requireNotNull(segmentOffset) { "segmentOffset is required" },
                payload = requireNotNull(payload) { "payload is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
