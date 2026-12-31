package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol
import org.bouncycastle.crypto.digests.Blake3Digest

class StreamOrderChecker(
    private val sessionKind: SessionKind,
    streamIndex: Int,
    manifest: ReceivedManifest,
) {
    private val manifestBoundsCheck = ManifestBoundsCheck(manifest, streamIndex)
    private var openChunk: OpenChunk? = null
    private var waitingRecord: Record.ChunkRecord? = null

    fun accept(record: Record): RecordDisposition {
        check(waitingRecord == null) { "a waiting stream takes no later record" }
        return if (record is Record.ChunkRecord) acceptChunkRecord(record) else RecordDisposition.ACCEPTED
    }

    fun acceptWaitingRecord(): RecordDisposition {
        val record = checkNotNull(waitingRecord) { "no record is waiting" }
        waitingRecord = null
        return acceptChunkRecord(record)
    }

    private fun acceptChunkRecord(record: Record.ChunkRecord): RecordDisposition {
        sessionKind.requireAllows(record)
        requireStreamOrder(record)
        if (manifestBoundsCheck.check(record) == RecordDisposition.WAITS_FOR_ENTRY) {
            waitingRecord = record
            return RecordDisposition.WAITS_FOR_ENTRY
        }
        val chunk = openChunk ?: OpenChunk(record.entryIndex, record.chunkIndex)
        return when (record) {
            is DataSegment -> acceptSegment(chunk, record)
            is ChunkEnd -> acceptChunkEnd(chunk, record)
        }
    }

    private fun requireStreamOrder(record: Record.ChunkRecord) {
        val chunk = openChunk
        val isOfOpenChunk =
            chunk == null || (chunk.entryIndex == record.entryIndex && chunk.chunkIndex == record.chunkIndex)
        val declaredByteCount =
            when (record) {
                is DataSegment -> record.segmentOffset
                is ChunkEnd -> record.chunkLength
            }
        checkProtocol(
            isOfOpenChunk && declaredByteCount == (chunk?.receivedByteCount ?: 0L),
            ProtocolFailure.PROTOCOL_VIOLATION,
        )
    }

    private fun acceptSegment(
        chunk: OpenChunk,
        segment: DataSegment,
    ): RecordDisposition {
        chunk.digest.update(segment.payloadArray, segment.payloadOffset, segment.payloadLength)
        chunk.receivedByteCount += segment.payloadLength
        openChunk = chunk
        return RecordDisposition.ACCEPTED
    }

    private fun acceptChunkEnd(
        chunk: OpenChunk,
        chunkEnd: ChunkEnd,
    ): RecordDisposition {
        openChunk = null
        val digest = ByteArray(chunk.digest.digestSize)
        chunk.digest.doFinal(digest, 0)
        val isVerified = digest.contentEquals(chunkEnd.blake3Digest)
        return if (isVerified) RecordDisposition.CHUNK_VERIFIED else RecordDisposition.CHUNK_DIGEST_MISMATCH
    }

    private class OpenChunk(
        val entryIndex: Long,
        val chunkIndex: Long,
    ) {
        val digest = Blake3Digest()
        var receivedByteCount = 0L
    }
}
