package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertIs
import kotlin.test.assertNull
import kotlin.test.assertSame

class RecordCodecTest {
    @Test
    fun `refuses to encode a record that breaks a limit`() {
        val records =
            listOf(
                Record.ControlMessage(ByteArray(1)),
                Record.ControlMessage(ByteArray(65_519)),
                segment(chunkIndex = 1L shl 30, payloadSize = 1),
                segment(chunkIndex = 0, payloadSize = 0),
                segment(chunkIndex = 0, payloadSize = 65_507),
                segment(entryIndex = 10_000_000, payloadSize = 1),
                segment(segmentOffset = 8_388_607, payloadSize = 2),
                chunkEnd(entryIndex = 10_000_000),
                chunkEnd(chunkLength = 8_388_609),
                chunkEnd(digestSize = 31),
                chunkEnd(digestSize = 33),
            )

        records.forEach { record ->
            val refused = assertFailsWith<EncodingException> { RecordCodec.encode(record) }
            assertNull(refused.messageType)
        }
    }

    @Test
    fun `accepts the largest values of the fixed limits`() {
        RecordCodec.encode(segment(segmentOffset = 8_388_606, payloadSize = 2))
        RecordCodec.decode(RecordCodec.encode(chunkEnd(entryIndex = 9_999_999, chunkLength = 8_388_608)))
    }

    @Test
    fun `refuses to decode a chunk length above one chunk`() {
        val plaintext = RecordCodec.encode(chunkEnd(chunkLength = 8_388_608))
        plaintext[12] = 1

        assertViolation { RecordCodec.decode(plaintext) }
    }

    @Test
    fun `refuses a plaintext that is empty or longer than one record`() {
        assertViolation { RecordCodec.decode(ByteArray(0)) }
        assertViolation { RecordCodec.decode(ByteArray(65_520) { 1 }) }
    }

    @Test
    fun `decodes the record in a range of a larger array`() {
        val record = RecordCodec.encode(chunkEnd(chunkLength = 7))
        val buffer = byteArrayOf(9, 9, 9) + record + byteArrayOf(9)

        val decoded = assertIs<ChunkEnd>(RecordCodec.decode(buffer, 3, record.size))

        assertEquals(7L, decoded.chunkLength)
        assertViolation { RecordCodec.decode(buffer, 3, record.size + 1) }
        assertViolation { RecordCodec.decode(buffer, 3, 0) }
        assertViolation { RecordCodec.decode(ByteArray(70_000) { 1 }, 1, 65_520) }
        listOf(-1 to 1, 0 to buffer.size + 1, buffer.size to 1, 0 to -1).forEach { (offset, length) ->
            assertFailsWith<IllegalArgumentException> { RecordCodec.decode(buffer, offset, length) }
        }
    }

    private fun assertViolation(action: () -> Unit) {
        val exception = assertFailsWith<ProtocolException> { action() }

        assertEquals(ProtocolFailure.PROTOCOL_VIOLATION, exception.failure)
    }

    @Test
    fun `a decoded data segment refers to its range in the array that was decoded`() {
        val frame = byteArrayOf(9) + RecordCodec.encode(segment(payloadSize = 5)) + byteArrayOf(9)

        val decoded = assertIs<DataSegment>(RecordCodec.decode(frame, 1, frame.size - 2))

        assertSame(frame, decoded.payloadArray)
        assertEquals(14 to 5, decoded.payloadOffset to decoded.payloadLength)
    }

    @Test
    fun `a decoded control message refers to its range in the array that was decoded`() {
        val record = RecordCodec.encode(Record.ControlMessage("{}".encodeToByteArray()))
        val frame = byteArrayOf(9) + record + byteArrayOf(9)

        val decoded = assertIs<Record.ControlMessage>(RecordCodec.decode(frame, 1, record.size))

        assertSame(frame, decoded.bodyArray)
        assertEquals(2 to 2, decoded.bodyOffset to decoded.bodyLength)
        assertEquals("{}", decoded.body.decodeToString())
        assertContentEquals(record, RecordCodec.encode(decoded))
    }

    @Test
    fun `a payload range outside its array is refused`() {
        listOf(-1 to 1, 0 to 5, 5 to 0, 2 to -1).forEach { (offset, length) ->
            assertFailsWith<IllegalArgumentException> { DataSegment.builder().payload(ByteArray(4), offset, length) }
        }
    }

    private fun segment(
        entryIndex: Long = 0,
        chunkIndex: Long = 0,
        segmentOffset: Long = 0,
        payloadSize: Int,
    ) = DataSegment
        .builder()
        .entryIndex(entryIndex)
        .chunkIndex(chunkIndex)
        .segmentOffset(segmentOffset)
        .payload(ByteArray(payloadSize))
        .build()

    private fun chunkEnd(
        entryIndex: Long = 0,
        chunkLength: Long = 0,
        digestSize: Int = 32,
    ) = ChunkEnd
        .builder()
        .entryIndex(entryIndex)
        .chunkIndex(0)
        .chunkLength(chunkLength)
        .blake3Digest(ByteArray(digestSize))
        .build()
}
