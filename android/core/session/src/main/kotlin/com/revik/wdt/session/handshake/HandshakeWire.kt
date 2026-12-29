package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import java.io.Closeable

private const val DISCARD_BUFFER_BYTES = 512

internal class HandshakeWire(
    private val attempt: HandshakeAttempt,
    private val connection: ByteConnection,
    private val deadlines: HandshakeDeadlines,
) {
    private val frames = FrameReader(connection, deadlines::requireWithinCurrent)

    fun writePreamble(preamble: ByteArray) = write(preamble)

    fun readPreamble(): ByteArray = awaiting { frames.readExactly(Preamble.LENGTH_BYTES) }

    fun writeMessage(message: ByteArray) = write(framed(message))

    fun readMessage(message: HandshakeMessage): ByteArray =
        awaiting {
            frames.readFrame(message.lengthBytes, SessionFailure.Handshake(HandshakeFailureKind.MESSAGE_LENGTH))
        }

    fun <R : Closeable> owning(resource: R): R = attempt.owning(resource)

    fun requireStillWanted() {
        deadlines.requireWithinPhase()
        attempt.ensureOpen()
    }

    fun closeRefused(
        refusal: SessionFailure,
        isPeerEndAwaited: Boolean,
    ): Nothing {
        attempt.decide(refusal)
        connection.endOutput()
        if (isPeerEndAwaited) deadlines.withinFrameDeadline(::discardUntilPeerEnd)
        connection.close()
        throw SessionException(refusal)
    }

    private fun discardUntilPeerEnd() {
        val discarded = ByteArray(DISCARD_BUFFER_BYTES)
        var received = 0
        while (received >= 0) {
            received = connection.read(discarded, 0, discarded.size)
            deadlines.requireWithinCurrent()
        }
    }

    private fun write(bytes: ByteArray) {
        requireStillWanted()
        connection.write(bytes)
    }

    private fun <R> awaiting(wait: () -> R): R {
        attempt.ensureOpen()
        return deadlines.withinFrameDeadline(wait)
    }
}
