package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol

class ManifestBoundsCheck(
    private val manifest: ReceivedManifest,
    private val streamIndex: Int,
) {
    init {
        require(streamIndex in 0 until ProtocolLimits.MAXIMUM_PARALLEL_STREAMS) { "streamIndex is outside 0 to 3" }
    }

    fun check(record: Record.ChunkRecord): RecordDisposition {
        val entry = manifest.entry(record.entryIndex)
        if (entry == null) {
            val canStillBeListed = streamIndex != CONTROL_STREAM_INDEX && !manifest.isComplete
            checkProtocol(canStillBeListed, ProtocolFailure.PROTOCOL_VIOLATION)
            return RecordDisposition.WAITS_FOR_ENTRY
        }
        if (entry !is ManifestEntryShape.File || record.chunkIndex >= entry.chunkCount) {
            throw ProtocolException(ProtocolFailure.PROTOCOL_VIOLATION)
        }
        val chunkLength = entry.chunkLength(record.chunkIndex)
        val fitsChunk =
            when (record) {
                is DataSegment -> record.segmentOffset + record.payloadLength <= chunkLength
                is ChunkEnd -> record.chunkLength == chunkLength
            }
        checkProtocol(fitsChunk, ProtocolFailure.PROTOCOL_VIOLATION)
        return RecordDisposition.ACCEPTED
    }

    private companion object {
        const val CONTROL_STREAM_INDEX = 0
    }
}
