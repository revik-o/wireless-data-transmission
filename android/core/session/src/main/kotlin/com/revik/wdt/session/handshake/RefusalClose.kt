package com.revik.wdt.session.handshake

import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import java.io.Closeable

private const val MAXIMUM_DISCARDED_PREAMBLE_REFUSAL_BYTES = 513L

internal class RefusalClose(
    private val ownership: AttemptOwnership,
    private val connection: ByteConnection,
    private val deadlines: HandshakeDeadlines,
) {
    fun sendingPreambleRefusal(
        refusal: SessionFailure,
        answer: ByteArray,
    ): Nothing {
        deadlines.requireWithinPhase()
        ownership.decide(refusal)
        val reset = { ownership.abandon(SessionFailure.ClosedLocally) }
        Closeable(reset).use {
            connection.write(answer)
            deadlines.withinClosingDeadline(reset, isCutByPhase = true) {
                connection.discardUntilPeerEnd(MAXIMUM_DISCARDED_PREAMBLE_REFUSAL_BYTES) {
                    !deadlines.isCurrentExpired()
                }
            }
        }
        throw SessionException(refusal)
    }

    fun sendingLastRecord(
        refusal: SessionFailure,
        frame: ByteArray,
        isStranger: Boolean,
        spent: Closeable,
    ): Nothing {
        writeLastRecord(refusal, frame)
        ownership.dispose(spent)
        awaitPeerEnd(isStranger)
        throw SessionException(refusal)
    }

    private fun writeLastRecord(
        refusal: SessionFailure,
        frame: ByteArray,
    ) {
        deadlines.requireWithinPhase()
        ownership.decide(refusal)
        deadlines.withinClosingDeadline {
            connection.write(frame)
            deadlines.requireWithinCurrent()
            connection.endOutput()
        }
    }

    private fun awaitPeerEnd(isStranger: Boolean) {
        val reset = { ownership.abandon(SessionFailure.ClosedLocally) }
        val endConnection: () -> Unit = if (isStranger) reset else connection::close
        if (!isStranger) ownership.withholdReset()
        Closeable(endConnection).use {
            deadlines.withinClosingDeadline(endConnection) {
                connection.discardUntilPeerEnd { !deadlines.isCurrentExpired() }
            }
        }
    }
}
