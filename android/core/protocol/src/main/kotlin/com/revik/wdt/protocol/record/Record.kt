package com.revik.wdt.protocol.record

sealed interface Record {
    class ControlMessage(
        val body: ByteArray,
    ) : Record

    sealed interface ChunkRecord : Record {
        val entryIndex: Long
        val chunkIndex: Long
    }

    data object Ping : Record

    data object Pong : Record
}
