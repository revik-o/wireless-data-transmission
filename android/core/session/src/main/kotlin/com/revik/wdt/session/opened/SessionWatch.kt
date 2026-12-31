package com.revik.wdt.session.opened

import com.revik.wdt.protocol.ProtocolTimeouts
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.sessionFailureOf
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.update

internal class SessionWatch(
    private val clock: MonotonicClock,
    @Volatile private var bindingEndsAt: Long?,
) {
    private val pace = MutableStateFlow(Pace(SessionActivity.IDLE, null))
    val silence = SilenceClock(clock)

    @Volatile
    private var writeStartedAt: Long? = null

    @Volatile
    private var sentAt = clock.milliseconds()

    fun setActivity(activity: SessionActivity) = pace.update { current -> current.copy(activity = activity) }

    fun bindingCompleted() {
        bindingEndsAt = null
    }

    fun writeStarted() {
        sentAt = clock.milliseconds()
        writeStartedAt = sentAt
    }

    fun writeCompleted() {
        writeStartedAt = null
    }

    fun writerFailed(failure: SessionFailure) {
        val endsAt = clock.milliseconds() + ProtocolTimeouts.READING_AFTER_WRITER_FAILURE_MILLISECONDS
        writeCompleted()
        pace.update { current -> current.copy(writerFailure = WriterFailure(failure, endsAt)) }
    }

    fun overdue(): SessionFailure? = overdue(clock.milliseconds(), pace.value)

    private fun overdue(
        now: Long,
        current: Pace,
    ): SessionFailure? {
        val (activity, writerFailure) = current
        val silentSince = silence.startedAtMilliseconds
        val writingSince = writeStartedAt
        val unboundUntil = bindingEndsAt
        return when {
            unboundUntil != null && now >= unboundUntil -> {
                SessionFailure.BindingDeadlineMissed
            }

            writerFailure != null && (silence.isDeliveryBlocked || now >= writerFailure.endsAt) -> {
                writerFailure.failure
            }

            silentSince != null && now - silentSince >= activity.silenceMilliseconds -> {
                SessionFailure.SilenceTimeout
            }

            writingSince != null && now - writingSince >= ProtocolTimeouts.WRITE_STALL_MILLISECONDS -> {
                SessionFailure.WriteStall
            }

            else -> {
                null
            }
        }
    }

    suspend fun run(
        onOverdue: (SessionFailure) -> Unit,
        sendPing: () -> Unit,
    ) {
        val watching = runCatching { pace.collectLatest { changedPace -> onOverdue(awaitOverdue(sendPing)) } }
        val thrown = watching.exceptionOrNull() ?: return
        currentCoroutineContext().ensureActive()
        onOverdue(sessionFailureOf(thrown))
    }

    private suspend fun awaitOverdue(sendPing: () -> Unit): SessionFailure {
        while (true) {
            val now = clock.milliseconds()
            val current = pace.value
            overdue(now, current)?.let { failure -> return failure }
            if (now - sentAt >= current.activity.pingMilliseconds) {
                sentAt = now
                sendPing()
            }
            clock.awaitMilliseconds(nextWake(current))
        }
    }

    private fun nextWake(current: Pace): Long {
        val now = clock.milliseconds()
        val silent = (silence.startedAtMilliseconds ?: now) + current.activity.silenceMilliseconds
        val stall = (writeStartedAt ?: now) + ProtocolTimeouts.WRITE_STALL_MILLISECONDS
        val ping = sentAt + current.activity.pingMilliseconds
        val failed = current.writerFailure?.endsAt ?: Long.MAX_VALUE
        return minOf(silent, stall, ping, failed, bindingEndsAt ?: Long.MAX_VALUE)
    }

    private data class Pace(
        val activity: SessionActivity,
        val writerFailure: WriterFailure?,
    )

    private data class WriterFailure(
        val failure: SessionFailure,
        val endsAt: Long,
    )
}
