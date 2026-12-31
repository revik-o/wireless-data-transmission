package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol
import java.nio.ByteBuffer

private fun Record.ControlMessage.plaintextOfType(type: Byte): ByteArray =
    ByteArray(1 + bodyLength).also { plaintext ->
        plaintext[0] = type
        bodyArray.copyInto(plaintext, 1, bodyOffset, bodyOffset + bodyLength)
    }

object RecordCodec {
    private const val CONTROL_MESSAGE_TYPE: Byte = 0x01
    private const val DATA_SEGMENT_TYPE: Byte = 0x02
    private const val CHUNK_END_TYPE: Byte = 0x03
    private const val PING_TYPE: Byte = 0x04
    private const val PONG_TYPE: Byte = 0x05
    private const val TYPE_BYTES = 1
    private const val DATA_SEGMENT_HEADER_BYTES = 12
    private const val CHUNK_END_BODY_BYTES = 44
    private const val MAXIMUM_UNSIGNED_INTEGER = 0xFFFF_FFFFL
    private val plaintextLengths = TYPE_BYTES..ProtocolLimits.MAXIMUM_RECORD_PLAINTEXT_BYTES

    fun checkTransportFrameLength(frameLength: Int) {
        checkProtocol(
            frameLength in ProtocolLimits.MINIMUM_TRANSPORT_FRAME_BYTES..ProtocolLimits.MAXIMUM_TRANSPORT_FRAME_BYTES,
            ProtocolFailure.PROTOCOL_VIOLATION,
        )
    }

    fun decode(
        buffer: ByteArray,
        offset: Int = 0,
        length: Int = buffer.size - offset,
    ): Record {
        require(offset >= 0 && length >= 0 && length <= buffer.size - offset) { "the record lies outside the array" }
        checkProtocol(length in plaintextLengths, ProtocolFailure.PROTOCOL_VIOLATION)
        val body = ByteBuffer.wrap(buffer, offset + TYPE_BYTES, length - TYPE_BYTES)
        val record =
            when (buffer[offset]) {
                CONTROL_MESSAGE_TYPE -> {
                    Record.ControlMessage(body)
                }

                DATA_SEGMENT_TYPE -> {
                    decodeDataSegment(body)
                }

                CHUNK_END_TYPE -> {
                    decodeChunkEnd(body)
                }

                PING_TYPE -> {
                    withoutBody(Record.Ping, body)
                }

                PONG_TYPE -> {
                    withoutBody(Record.Pong, body)
                }

                else -> {
                    throw ProtocolException(ProtocolFailure.PROTOCOL_VIOLATION)
                }
            }
        RecordLimits.check(record)
        return record
    }

    fun encode(record: Record): ByteArray {
        refuseUnlessSendable(record)
        return when (record) {
            is Record.ControlMessage -> record.plaintextOfType(CONTROL_MESSAGE_TYPE)
            is DataSegment -> encodeDataSegment(record)
            is ChunkEnd -> encodeChunkEnd(record)
            Record.Ping -> byteArrayOf(PING_TYPE)
            Record.Pong -> byteArrayOf(PONG_TYPE)
        }
    }

    private fun refuseUnlessSendable(record: Record) {
        try {
            RecordLimits.check(record)
        } catch (ignored: ProtocolException) {
            throw EncodingException()
        }
    }

    private fun withoutBody(
        record: Record,
        body: ByteBuffer,
    ): Record {
        checkProtocol(!body.hasRemaining(), ProtocolFailure.PROTOCOL_VIOLATION)
        return record
    }

    private fun decodeDataSegment(body: ByteBuffer): DataSegment {
        checkProtocol(body.remaining() > DATA_SEGMENT_HEADER_BYTES, ProtocolFailure.PROTOCOL_VIOLATION)
        return DataSegment
            .builder()
            .entryIndex(unsignedInteger(body))
            .chunkIndex(unsignedInteger(body))
            .segmentOffset(unsignedInteger(body))
            .payload(body.array(), body.position(), body.remaining())
            .build()
    }

    private fun decodeChunkEnd(body: ByteBuffer): ChunkEnd {
        checkProtocol(body.remaining() == CHUNK_END_BODY_BYTES, ProtocolFailure.PROTOCOL_VIOLATION)
        return ChunkEnd
            .builder()
            .entryIndex(unsignedInteger(body))
            .chunkIndex(unsignedInteger(body))
            .chunkLength(unsignedInteger(body))
            .blake3Digest(remainingBytes(body))
            .build()
    }

    private fun encodeDataSegment(segment: DataSegment): ByteArray =
        ByteBuffer
            .allocate(TYPE_BYTES + DATA_SEGMENT_HEADER_BYTES + segment.payloadLength)
            .put(DATA_SEGMENT_TYPE)
            .putInt(segment.entryIndex.toInt())
            .putInt(segment.chunkIndex.toInt())
            .putInt(segment.segmentOffset.toInt())
            .put(segment.payloadArray, segment.payloadOffset, segment.payloadLength)
            .array()

    private fun encodeChunkEnd(chunkEnd: ChunkEnd): ByteArray =
        ByteBuffer
            .allocate(TYPE_BYTES + CHUNK_END_BODY_BYTES)
            .put(CHUNK_END_TYPE)
            .putInt(chunkEnd.entryIndex.toInt())
            .putInt(chunkEnd.chunkIndex.toInt())
            .putInt(chunkEnd.chunkLength.toInt())
            .put(chunkEnd.blake3Digest)
            .array()

    private fun unsignedInteger(body: ByteBuffer): Long = body.int.toLong() and MAXIMUM_UNSIGNED_INTEGER

    private fun remainingBytes(body: ByteBuffer): ByteArray =
        ByteArray(body.remaining()).also { bytes -> body.get(bytes) }
}
