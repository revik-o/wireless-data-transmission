package com.revik.wdt.spike.s3.session

import com.revik.wdt.spike.s3.wire.FlushMode
import com.revik.wdt.spike.s3.wire.SessionHeader
import java.net.InetSocketAddress

class SenderSettings private constructor(
    val address: InetSocketAddress,
    val totalBytes: Long,
    val chunkBytes: Int,
    val streamCount: Int,
    val batchChunks: Long,
    val flushMode: FlushMode,
) {
    fun headerForStream(streamIndex: Int): SessionHeader =
        SessionHeader.builder()
            .totalBytes(totalBytes)
            .chunkBytes(chunkBytes)
            .streamCount(streamCount)
            .streamIndex(streamIndex)
            .batchChunks(batchChunks)
            .flushMode(flushMode)
            .build()

    class Builder {
        private var address: InetSocketAddress? = null
        private var totalBytes: Long? = null
        private var chunkBytes: Int? = null
        private var streamCount: Int? = null
        private var batchChunks: Long? = null
        private var flushMode: FlushMode? = null

        fun address(address: InetSocketAddress) = apply { this.address = address }

        fun totalBytes(totalBytes: Long) = apply { this.totalBytes = totalBytes }

        fun chunkBytes(chunkBytes: Int) = apply { this.chunkBytes = chunkBytes }

        fun streamCount(streamCount: Int) = apply { this.streamCount = streamCount }

        fun batchChunks(batchChunks: Long) = apply { this.batchChunks = batchChunks }

        fun flushMode(flushMode: FlushMode) = apply { this.flushMode = flushMode }

        fun build() =
            SenderSettings(
                address = requireNotNull(address) { "address is required" },
                totalBytes = requireNotNull(totalBytes) { "totalBytes is required" },
                chunkBytes = requireNotNull(chunkBytes) { "chunkBytes is required" },
                streamCount = requireNotNull(streamCount) { "streamCount is required" },
                batchChunks = requireNotNull(batchChunks) { "batchChunks is required" },
                flushMode = requireNotNull(flushMode) { "flushMode is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
