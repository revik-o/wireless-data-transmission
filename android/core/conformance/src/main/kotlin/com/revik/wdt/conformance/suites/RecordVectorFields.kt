package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.protocol.record.ChunkEnd
import com.revik.wdt.protocol.record.DataSegment
import com.revik.wdt.protocol.record.Record

internal object RecordVectorFields {
    fun matches(
        record: Record,
        decoded: JsonObject?,
    ): Boolean {
        if (decoded == null) {
            return true
        }
        val recordType = decoded.requireString("recordType")
        return when (record) {
            is Record.ControlMessage -> {
                recordType == "controlMessage" &&
                    record.body.contentEquals(hexadecimalBytes(decoded.requireString("bodyHex")))
            }

            is DataSegment -> {
                recordType == "dataSegment" && matchesSegment(record, decoded)
            }

            is ChunkEnd -> {
                recordType == "chunkEnd" && matchesChunkEnd(record, decoded)
            }

            Record.Ping -> {
                recordType == "ping"
            }

            Record.Pong -> {
                recordType == "pong"
            }
        }
    }

    private fun matchesSegment(
        segment: DataSegment,
        decoded: JsonObject,
    ): Boolean =
        segment.entryIndex == decoded.requireInteger("entryIndex") &&
            segment.chunkIndex == decoded.requireInteger("chunkIndex") &&
            segment.segmentOffset == decoded.requireInteger("segmentOffset") &&
            segment.fileOffset.toString() == decoded.requireString("fileOffset")

    private fun matchesChunkEnd(
        chunkEnd: ChunkEnd,
        decoded: JsonObject,
    ): Boolean =
        chunkEnd.entryIndex == decoded.requireInteger("entryIndex") &&
            chunkEnd.chunkIndex == decoded.requireInteger("chunkIndex") &&
            chunkEnd.chunkLength == decoded.requireInteger("chunkLength") &&
            chunkEnd.blake3Digest.contentEquals(hexadecimalBytes(decoded.requireString("blake3DigestHex")))
}
