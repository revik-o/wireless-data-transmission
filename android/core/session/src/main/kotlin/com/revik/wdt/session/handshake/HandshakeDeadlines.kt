package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.ProtocolTimeouts
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collectLatest

internal class HandshakeDeadlines(
    private val clock: MonotonicClock,
    connectionEstablishedAtMilliseconds: Long,
) {
    private val phaseEnd = connectionEstablishedAtMilliseconds + ProtocolTimeouts.HANDSHAKE_PHASE_MILLISECONDS
    private val currentEnd = MutableStateFlow(phaseEnd)
    val missed = SessionFailure.Handshake(HandshakeFailureKind.DEADLINE)

    fun <R> withinFrameDeadline(wait: () -> R): R {
        val end = minOf(clock.milliseconds() + ProtocolTimeouts.HANDSHAKE_FRAME_MILLISECONDS, phaseEnd)
        currentEnd.value = end
        val outcome = wait()
        synchronized(this) {
            requireBefore(end)
            currentEnd.value = phaseEnd
        }
        return outcome
    }

    fun requireWithinPhase() = requireBefore(phaseEnd)

    fun requireWithinCurrent() = requireBefore(currentEnd.value)

    suspend fun expire(onMissed: () -> Unit) {
        currentEnd.collectLatest { end ->
            clock.awaitMilliseconds(end)
            synchronized(this) {
                if (currentEnd.value == end) onMissed()
            }
        }
    }

    private fun requireBefore(end: Long) {
        if (clock.milliseconds() >= end) throw SessionException(missed)
    }
}
