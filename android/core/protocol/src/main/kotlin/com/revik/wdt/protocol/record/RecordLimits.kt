package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol

internal object RecordLimits {
    private const val MAXIMUM_SEGMENT_PAYLOAD_BYTES = 65_506
    private const val DIGEST_BYTES = 32

    fun check(record: Record) {
        when (record) {
            is Record.ControlMessage -> checkControlMessage(record)
            is DataSegment -> checkDataSegment(record)
            is ChunkEnd -> checkChunkEnd(record)
            Record.Ping, Record.Pong -> Unit
        }
    }

    private fun checkControlMessage(message: Record.ControlMessage) {
        val allowedBytes = ProtocolLimits.MINIMUM_CONTROL_JSON_BYTES..ProtocolLimits.MAXIMUM_CONTROL_JSON_BYTES
        checkLimit(message.bodyLength in allowedBytes)
    }

    private fun checkDataSegment(segment: DataSegment) {
        checkPosition(segment)
        checkLimit(segment.payloadLength in 1..MAXIMUM_SEGMENT_PAYLOAD_BYTES)
        checkLimit(segment.segmentOffset in 0..ProtocolLimits.CHUNK_SIZE_BYTES - segment.payloadLength)
    }

    private fun checkChunkEnd(chunkEnd: ChunkEnd) {
        checkPosition(chunkEnd)
        checkLimit(chunkEnd.chunkLength in 0..ProtocolLimits.CHUNK_SIZE_BYTES)
        checkLimit(chunkEnd.blake3Digest.size == DIGEST_BYTES)
    }

    private fun checkPosition(record: Record.ChunkRecord) {
        checkLimit(record.entryIndex in 0..ProtocolLimits.MAXIMUM_ENTRY_INDEX)
        checkLimit(record.chunkIndex in 0..ProtocolLimits.MAXIMUM_CHUNK_INDEX)
    }

    private fun checkLimit(isMet: Boolean) = checkProtocol(isMet, ProtocolFailure.PROTOCOL_VIOLATION)
}
