package com.revik.wdt.protocol.record

import java.nio.ByteBuffer

sealed interface Record {
    class ControlMessage internal constructor(
        range: ByteBuffer,
    ) : Record {
        private val bodyRange = range.slice()
        val bodyArray: ByteArray get() = bodyRange.array()
        val bodyOffset: Int get() = bodyRange.arrayOffset()
        val bodyLength: Int get() = bodyRange.limit()
        val body: ByteArray by lazy { bodyArray.copyOfRange(bodyOffset, bodyOffset + bodyLength) }

        constructor(body: ByteArray) : this(ByteBuffer.wrap(body))
    }

    sealed interface ChunkRecord : Record {
        val entryIndex: Long
        val chunkIndex: Long
    }

    data object Ping : Record

    data object Pong : Record
}
