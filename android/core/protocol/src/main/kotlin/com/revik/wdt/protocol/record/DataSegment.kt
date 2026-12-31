package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.ProtocolLimits

class DataSegment private constructor(
    override val entryIndex: Long,
    override val chunkIndex: Long,
    val segmentOffset: Long,
    val payloadArray: ByteArray,
    val payloadOffset: Int,
    val payloadLength: Int,
) : Record.ChunkRecord {
    val fileOffset: Long get() = chunkIndex * ProtocolLimits.CHUNK_SIZE_BYTES + segmentOffset

    class Builder {
        private var entryIndex: Long? = null
        private var chunkIndex: Long? = null
        private var segmentOffset: Long? = null
        private var payloadArray: ByteArray? = null
        private var payloadOffset = 0
        private var payloadLength = 0

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun chunkIndex(chunkIndex: Long) = apply { this.chunkIndex = chunkIndex }

        fun segmentOffset(segmentOffset: Long) = apply { this.segmentOffset = segmentOffset }

        fun payload(
            array: ByteArray,
            offset: Int = 0,
            length: Int = array.size - offset,
        ) = apply {
            require(offset >= 0 && length >= 0 && length <= array.size - offset) {
                "the payload lies outside the array"
            }
            payloadArray = array
            payloadOffset = offset
            payloadLength = length
        }

        fun build() =
            DataSegment(
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                chunkIndex = requireNotNull(chunkIndex) { "chunkIndex is required" },
                segmentOffset = requireNotNull(segmentOffset) { "segmentOffset is required" },
                payloadArray = requireNotNull(payloadArray) { "payload is required" },
                payloadOffset = payloadOffset,
                payloadLength = payloadLength,
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
