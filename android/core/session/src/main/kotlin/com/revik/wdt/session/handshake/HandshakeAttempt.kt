package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoException
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.sessionFailureOf
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.Closeable
import java.io.IOException
import java.util.concurrent.atomic.AtomicBoolean

class HandshakeAttempt private constructor(
    private val connection: ByteConnection,
    private val clock: MonotonicClock,
    private val blockingDispatcher: CoroutineDispatcher,
    private val watchdogDispatcher: NeverBlockedDispatcher,
    private val connectionEstablishedAtMilliseconds: Long,
) : Closeable {
    private val ownership = AttemptOwnership(connection)
    private val isStarted = AtomicBoolean()

    internal val ownedResources: List<Closeable> get() = ownership.ownedResources

    override fun close() = ownership.abandon(SessionFailure.ClosedLocally)

    internal suspend fun <R : Closeable> run(
        steps: (HandshakeWire) -> R,
        takeOver: (R) -> Unit,
    ) {
        check(isStarted.compareAndSet(false, true)) { "a handshake attempt runs once" }
        Closeable(ownership::end).use { handOver(completed(steps), takeOver) }
    }

    private fun <R : Closeable> handOver(
        outcome: R,
        takeOver: (R) -> Unit,
    ) {
        var isTakenOver = false
        val endUnlessTakenOver =
            Closeable {
                if (!isTakenOver) outcome.use { connection.abortAndUnblockWithoutThrowing() }
            }
        endUnlessTakenOver.use {
            takeOver(outcome)
            isTakenOver = true
        }
    }

    private suspend fun <R : Closeable> completed(steps: (HandshakeWire) -> R): R {
        val deadlines = HandshakeDeadlines(clock, connectionEstablishedAtMilliseconds)
        val outcome = watched(deadlines) { steps(HandshakeWire(ownership, connection, deadlines)) }
        ownership.complete(deadlines::requireWithinPhase)
        return outcome
    }

    private suspend fun <R> watched(
        deadlines: HandshakeDeadlines,
        steps: () -> R,
    ): R =
        coroutineScope {
            val blocking = async(blockingDispatcher) { reportingFailures(steps) }
            val watchdog =
                launch(watchdogDispatcher.dispatcher, CoroutineStart.UNDISPATCHED) {
                    try {
                        deadlines.expire { ownership.abandon(deadlines.missed) }
                    } finally {
                        if (!blocking.isCompleted) {
                            close()
                            withContext(NonCancellable) { expireUntilEnded(blocking, deadlines) }
                        }
                    }
                }
            try {
                blocking.await()
            } finally {
                watchdog.cancel()
            }
        }

    private suspend fun expireUntilEnded(
        blocking: Job,
        deadlines: HandshakeDeadlines,
    ) = coroutineScope {
        val timer = launch { deadlines.expire { ownership.abandon(deadlines.missed) } }
        blocking.join()
        timer.cancel()
    }

    private fun <R> CoroutineScope.reportingFailures(steps: () -> R): R =
        try {
            steps()
        } catch (exception: SessionException) {
            throw reported(exception.failure, exception)
        } catch (exception: CryptoException) {
            throw reported(sessionFailureOf(exception.failure), exception)
        } catch (exception: ProtocolException) {
            throw reported(sessionFailureOf(exception.failure), exception)
        } catch (exception: IOException) {
            throw reported(SessionFailure.ConnectionFailed(exception), exception)
        }

    private fun CoroutineScope.reported(
        failure: SessionFailure,
        cause: Exception,
    ): SessionException {
        ensureActive()
        return SessionException(ownership.reasonFor(failure), cause)
    }

    class Builder {
        private var connection: ByteConnection? = null
        private var clock: MonotonicClock? = null
        private var blockingDispatcher: CoroutineDispatcher? = null
        private var watchdogDispatcher: NeverBlockedDispatcher? = null
        private var establishedAtMilliseconds: Long? = null

        fun connection(connection: ByteConnection) = apply { this.connection = connection }

        fun clock(clock: MonotonicClock) = apply { this.clock = clock }

        fun blockingDispatcher(blockingDispatcher: CoroutineDispatcher) =
            apply { this.blockingDispatcher = blockingDispatcher }

        fun watchdogDispatcher(watchdogDispatcher: NeverBlockedDispatcher) =
            apply { this.watchdogDispatcher = watchdogDispatcher }

        fun connectionEstablishedAtMilliseconds(instant: Long) = apply { this.establishedAtMilliseconds = instant }

        fun build(): HandshakeAttempt {
            val watchdog = requireNotNull(watchdogDispatcher) { "watchdogDispatcher is required" }
            require(watchdog.dispatcher !== blockingDispatcher) { "blocking work must not run on the watchdog" }
            return HandshakeAttempt(
                connection = requireNotNull(connection) { "connection is required" },
                clock = requireNotNull(clock) { "clock is required" },
                blockingDispatcher = requireNotNull(blockingDispatcher) { "blockingDispatcher is required" },
                watchdogDispatcher = watchdog,
                connectionEstablishedAtMilliseconds =
                    requireNotNull(establishedAtMilliseconds) { "connectionEstablishedAtMilliseconds is required" },
            )
        }
    }

    companion object {
        fun builder() = Builder()
    }
}
