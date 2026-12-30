package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.ProtocolTimeouts
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collectLatest

private const val CLOSING_WAIT_MILLISECONDS = 5_000L

internal class HandshakeDeadlines(
    private val clock: MonotonicClock,
    connectionEstablishedAtMilliseconds: Long,
) {
    private val phaseEnd =
        minOf(connectionEstablishedAtMilliseconds, clock.milliseconds()) +
            ProtocolTimeouts.HANDSHAKE_PHASE_MILLISECONDS
    private val current = MutableStateFlow(Expiry(phaseEnd))
    val missed = SessionFailure.Handshake(HandshakeFailureKind.DEADLINE)

    fun <R> withinFrameDeadline(wait: () -> R): R {
        val end = minOf(clock.milliseconds() + ProtocolTimeouts.HANDSHAKE_FRAME_MILLISECONDS, phaseEnd)
        current.value = Expiry(end)
        val outcome = wait()
        synchronized(this) {
            requireBefore(end)
            current.value = Expiry(phaseEnd)
        }
        return outcome
    }

    fun <R> withinClosingDeadline(
        onExpired: (() -> Unit)? = null,
        isCutByPhase: Boolean = false,
        wait: () -> R,
    ): R {
        val waitEnd = clock.milliseconds() + CLOSING_WAIT_MILLISECONDS
        val closing = Expiry(if (isCutByPhase) minOf(waitEnd, phaseEnd) else waitEnd, onExpired)
        synchronized(this) { current.value = closing }
        return wait()
    }

    fun isCurrentExpired(): Boolean = clock.milliseconds() >= current.value.end

    fun requireWithinPhase() = requireBefore(phaseEnd)

    fun requireWithinCurrent() = requireBefore(current.value.end)

    suspend fun expire(onMissed: () -> Unit) {
        current.collectLatest { expiry ->
            clock.awaitMilliseconds(expiry.end)
            synchronized(this) {
                if (current.value === expiry) (expiry.onExpired ?: onMissed)()
            }
        }
    }

    private fun requireBefore(end: Long) {
        if (clock.milliseconds() >= end) throw SessionException(missed)
    }

    private class Expiry(
        val end: Long,
        val onExpired: (() -> Unit)? = null,
    )
}
