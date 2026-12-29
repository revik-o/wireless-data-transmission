package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import java.io.Closeable

internal class HandshakeWire(
    private val ownership: AttemptOwnership,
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

    fun <R : Closeable> owning(resource: R): R = ownership.owning(resource)

    fun refusalClose() = RefusalClose(ownership, connection, deadlines)

    fun requireStillWanted() {
        deadlines.requireWithinPhase()
        ownership.ensureOpen()
    }

    fun closeRefused(
        refusal: SessionFailure,
        isPeerEndAwaited: Boolean,
    ): Nothing {
        ownership.decide(refusal)
        connection.endOutput()
        if (isPeerEndAwaited) {
            deadlines.withinFrameDeadline { connection.discardUntilPeerEnd { !deadlines.isCurrentExpired() } }
        }
        connection.close()
        throw SessionException(refusal)
    }

    private fun write(bytes: ByteArray) {
        requireStillWanted()
        connection.write(bytes)
    }

    private fun <R> awaiting(wait: () -> R): R {
        ownership.ensureOpen()
        return deadlines.withinFrameDeadline(wait)
    }
}
