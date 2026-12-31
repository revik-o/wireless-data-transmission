package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import java.io.Closeable

private const val RECORD_TYPE_AND_TAG_BYTES = 17

private const val MAXIMUM_FIRST_RECORD_FRAME_BYTES =
    ProtocolLimits.MAXIMUM_FIRST_RECORD_BYTES + RECORD_TYPE_AND_TAG_BYTES

private val firstRecordFrameLengths =
    ProtocolLimits.MINIMUM_TRANSPORT_FRAME_BYTES..MAXIMUM_FIRST_RECORD_FRAME_BYTES

internal class HandshakeWire(
    private val ownership: AttemptOwnership,
    val connection: ByteConnection,
    private val deadlines: HandshakeDeadlines,
) {
    private val frames = FrameReader(connection, deadlines::requireWithinCurrent)

    fun write(bytes: ByteArray) {
        requireStillWanted()
        connection.write(bytes)
    }

    fun readPreamble(): ByteArray = awaiting { frames.readExactly(Preamble.LENGTH_BYTES) }

    fun writeMessage(message: ByteArray) = write(framed(message))

    fun readMessage(message: HandshakeMessage): ByteArray =
        awaiting {
            frames.readFrame(message.lengthBytes, SessionFailure.Handshake(HandshakeFailureKind.MESSAGE_LENGTH))
        }

    fun readFirstRecordFrame(): ByteArray {
        ownership.ensureOpen()
        val violation = SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION)
        return frames.readFrame(firstRecordFrameLengths, violation)
    }

    fun <R : Closeable> owning(resource: R): R = ownership.owning(resource)

    fun dispose(resource: Closeable) = ownership.dispose(resource)

    fun refusalClose() = RefusalClose(ownership, connection, deadlines)

    val clock: MonotonicClock get() = deadlines.clock

    fun requireStillWanted() {
        deadlines.requireWithinPhase()
        ownership.ensureOpen()
    }

    fun closeRefused(refusal: SessionFailure): Nothing {
        ownership.decide(refusal)
        connection.endOutput()
        connection.close()
        throw SessionException(refusal)
    }

    private fun <R> awaiting(wait: () -> R): R {
        ownership.ensureOpen()
        return deadlines.withinFrameDeadline(wait)
    }
}
