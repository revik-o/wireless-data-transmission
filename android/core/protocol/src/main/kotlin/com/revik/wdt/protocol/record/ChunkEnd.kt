package com.revik.wdt.protocol.record

class ChunkEnd private constructor(
    override val entryIndex: Long,
    override val chunkIndex: Long,
    val chunkLength: Long,
    val blake3Digest: ByteArray,
) : Record.ChunkRecord {
    class Builder {
        private var entryIndex: Long? = null
        private var chunkIndex: Long? = null
        private var chunkLength: Long? = null
        private var blake3Digest: ByteArray? = null

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun chunkIndex(chunkIndex: Long) = apply { this.chunkIndex = chunkIndex }

        fun chunkLength(chunkLength: Long) = apply { this.chunkLength = chunkLength }

        fun blake3Digest(blake3Digest: ByteArray) = apply { this.blake3Digest = blake3Digest }

        fun build() =
            ChunkEnd(
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                chunkIndex = requireNotNull(chunkIndex) { "chunkIndex is required" },
                chunkLength = requireNotNull(chunkLength) { "chunkLength is required" },
                blake3Digest = requireNotNull(blake3Digest) { "blake3Digest is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
