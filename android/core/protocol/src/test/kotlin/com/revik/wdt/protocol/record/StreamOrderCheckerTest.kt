package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import org.bouncycastle.crypto.digests.Blake3Digest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class StreamOrderCheckerTest {
    private val manifest = GrowingManifest()

    @Test
    fun `a session that carries no chunks refuses segments and chunk ends`() {
        manifest.entries[0] = ManifestEntryShape.File(3)

        listOf(SessionKind.PRESENCE, SessionKind.WITHOUT_TRANSFER).forEach { sessionKind ->
            listOf(segment(byteArrayOf(1, 2, 3)), chunkEnd(byteArrayOf(1, 2, 3))).forEach { record ->
                assertViolation { StreamOrderChecker(sessionKind, streamIndex = 1, manifest).accept(record) }
            }
            val checker = StreamOrderChecker(sessionKind, streamIndex = 1, manifest)
            assertEquals(RecordDisposition.ACCEPTED, checker.accept(Record.Ping))
        }
    }

    @Test
    fun `a waiting stream keeps one record, changes nothing and takes no later record`() {
        val checker = dataStreamChecker()

        assertEquals(RecordDisposition.WAITS_FOR_ENTRY, checker.accept(segment(byteArrayOf(1, 2, 3))))
        assertEquals(RecordDisposition.WAITS_FOR_ENTRY, checker.acceptWaitingRecord())
        assertFailsWith<IllegalStateException> { checker.accept(Record.Ping) }
        assertFailsWith<IllegalStateException> { checker.accept(segment(byteArrayOf(1, 2, 3))) }
        manifest.entries[0] = ManifestEntryShape.File(6)
        assertEquals(RecordDisposition.ACCEPTED, checker.acceptWaitingRecord())
        assertFailsWith<IllegalStateException> { checker.acceptWaitingRecord() }
        checker.accept(segment(byteArrayOf(4, 5, 6), segmentOffset = 3))

        val disposition = checker.accept(chunkEnd(byteArrayOf(1, 2, 3, 4, 5, 6)))

        assertEquals(RecordDisposition.CHUNK_VERIFIED, disposition)
    }

    @Test
    fun `a waiting record is refused when the manifest completes without its entry`() {
        val checker = dataStreamChecker()
        checker.accept(segment(byteArrayOf(1)))

        manifest.isComplete = true

        assertViolation { checker.acceptWaitingRecord() }
    }

    @Test
    fun `a record of another chunk is refused before its listing is asked`() {
        manifest.entries[0] = ManifestEntryShape.File(6)
        val checker = dataStreamChecker()
        checker.accept(segment(byteArrayOf(1, 2, 3)))

        assertViolation { checker.accept(segment(byteArrayOf(4), entryIndex = 1, segmentOffset = 3)) }
    }

    @Test
    fun `a segment of another chunk at the open position is refused`() {
        val checker = checkerWithOpenChunk(sizeBytes = ProtocolLimits.CHUNK_SIZE_BYTES + 6)

        assertViolation { checker.accept(segment(byteArrayOf(4), chunkIndex = 1, segmentOffset = 3)) }
    }

    @Test
    fun `a chunk end of another chunk with the received length is refused`() {
        val checker = checkerWithOpenChunk(sizeBytes = ProtocolLimits.CHUNK_SIZE_BYTES + 3)

        assertViolation { checker.accept(chunkEnd(byteArrayOf(1, 2, 3), chunkIndex = 1)) }
    }

    @Test
    fun `a chunk end with the listed length before all its bytes is refused`() {
        val checker = checkerWithOpenChunk(sizeBytes = 6)

        assertViolation { checker.accept(chunkEnd(byteArrayOf(1, 2, 3, 4, 5, 6))) }
    }

    @Test
    fun `a zero-length chunk end that had to wait gives its digest result after the listing`() {
        val wrongDigest =
            ChunkEnd
                .builder()
                .entryIndex(0)
                .chunkIndex(0)
                .chunkLength(0)
                .blake3Digest(ByteArray(32))
                .build()

        listOf(
            chunkEnd(byteArrayOf()) to RecordDisposition.CHUNK_VERIFIED,
            wrongDigest to RecordDisposition.CHUNK_DIGEST_MISMATCH,
        ).forEach { (record, expectedDisposition) ->
            manifest.entries.clear()
            val checker = dataStreamChecker()
            assertEquals(RecordDisposition.WAITS_FOR_ENTRY, checker.accept(record))
            manifest.entries[0] = ManifestEntryShape.File(0)
            assertEquals(expectedDisposition, checker.acceptWaitingRecord())
        }
    }

    @Test
    fun `stream zero never waits for an entry`() {
        val checker = StreamOrderChecker(SessionKind.TRANSFER_STREAM, streamIndex = 0, manifest)

        assertViolation { checker.accept(segment(byteArrayOf(1))) }
    }

    @Test
    fun `a file size outside the safe integers is refused`() {
        assertFailsWith<IllegalArgumentException> { ManifestEntryShape.File(-1) }
        assertFailsWith<IllegalArgumentException> { ManifestEntryShape.File(9_007_199_254_740_992L) }
        assertEquals(1_073_741_824L, ManifestEntryShape.File(9_007_199_254_740_991L).chunkCount)
    }

    private fun dataStreamChecker() = StreamOrderChecker(SessionKind.TRANSFER_STREAM, streamIndex = 1, manifest)

    private fun checkerWithOpenChunk(sizeBytes: Long): StreamOrderChecker {
        manifest.entries[0] = ManifestEntryShape.File(sizeBytes)
        val checker = dataStreamChecker()
        checker.accept(segment(byteArrayOf(1, 2, 3)))
        return checker
    }

    private fun assertViolation(action: () -> Unit) {
        val exception = assertFailsWith<ProtocolException> { action() }

        assertEquals(ProtocolFailure.PROTOCOL_VIOLATION, exception.failure)
    }

    private fun segment(
        payload: ByteArray,
        entryIndex: Long = 0,
        chunkIndex: Long = 0,
        segmentOffset: Long = 0,
    ) = DataSegment
        .builder()
        .entryIndex(entryIndex)
        .chunkIndex(chunkIndex)
        .segmentOffset(segmentOffset)
        .payload(payload)
        .build()

    private fun chunkEnd(
        chunk: ByteArray,
        chunkIndex: Long = 0,
    ): ChunkEnd {
        val digest = Blake3Digest()
        digest.update(chunk, 0, chunk.size)
        val output = ByteArray(digest.digestSize)
        digest.doFinal(output, 0)
        return ChunkEnd
            .builder()
            .entryIndex(0)
            .chunkIndex(chunkIndex)
            .chunkLength(chunk.size.toLong())
            .blake3Digest(output)
            .build()
    }

    private class GrowingManifest : ReceivedManifest {
        val entries = mutableMapOf<Long, ManifestEntryShape>()
        override var isComplete = false

        override fun entry(entryIndex: Long): ManifestEntryShape? = entries[entryIndex]
    }
}
