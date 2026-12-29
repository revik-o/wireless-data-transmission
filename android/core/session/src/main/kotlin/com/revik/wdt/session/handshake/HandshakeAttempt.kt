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
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import java.io.Closeable
import java.io.IOException

class HandshakeAttempt private constructor(
    private val connection: ByteConnection,
    private val clock: MonotonicClock,
    private val blockingDispatcher: CoroutineDispatcher,
    private val watchdogDispatcher: NeverBlockedDispatcher,
    private val connectionEstablishedAtMilliseconds: Long,
) : Closeable {
    private val lock = Any()
    private val owned = mutableListOf<Closeable>()
    private var abandonedFor: SessionFailure? = null
    private var decided: SessionFailure? = null
    private var abortFailure: Throwable? = null
    private var isStarted = false
    private var isCompleted = false

    internal val ownedResources: List<Closeable> get() = synchronized(lock) { owned.toList() }

    override fun close() = abandon(SessionFailure.ClosedLocally)

    internal fun <R : Closeable> owning(resource: R): R {
        synchronized(lock) {
            owned.add(resource)
            abandonedFor?.let { failure ->
                resource.close()
                throw SessionException(failure)
            }
        }
        return resource
    }

    internal fun ensureOpen() {
        synchronized(lock) { abandonedFor }?.let { failure -> throw SessionException(failure) }
    }

    internal fun decide(refusal: SessionFailure) =
        synchronized(lock) {
            abandonedFor?.let { failure -> throw SessionException(failure) }
            decided = refusal
        }

    internal suspend fun <R : Closeable> run(steps: (HandshakeWire) -> R): R {
        synchronized(lock) {
            check(!isStarted) { "a handshake attempt runs once" }
            isStarted = true
        }
        return Closeable(::endUnlessCompleted).use { completed(steps) }
    }

    private fun endUnlessCompleted() {
        abandon(SessionFailure.ClosedLocally)
        synchronized(lock) { abortFailure }?.let { thrown -> throw thrown }
    }

    private suspend fun <R : Closeable> completed(steps: (HandshakeWire) -> R): R {
        val deadlines = HandshakeDeadlines(clock, connectionEstablishedAtMilliseconds)
        val outcome = watched(deadlines) { steps(HandshakeWire(this, connection, deadlines)) }
        synchronized(lock) {
            ensureOpen()
            deadlines.requireWithinPhase()
            isCompleted = true
        }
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
                        deadlines.expire { abandon(deadlines.missed) }
                    } finally {
                        if (!blocking.isCompleted) close()
                    }
                }
            try {
                blocking.await()
            } finally {
                watchdog.cancel()
            }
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
        return SessionException(synchronized(lock) { decided ?: abandonedFor } ?: failure, cause)
    }

    private fun abandon(failure: SessionFailure) {
        val resources =
            synchronized(lock) {
                if (isCompleted) return
                if (abandonedFor == null) abandonedFor = failure
                ownedResources
            }
        val thrown =
            runCatching {
                Closeable(connection::close).use { connection.abortAndUnblockWithoutThrowing() }
            }.exceptionOrNull()
        synchronized(lock) { abortFailure = abortFailure ?: thrown }
        resources.forEach { resource -> resource.close() }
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
