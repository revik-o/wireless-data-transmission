package com.revik.wdt.session.opened

import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.SessionFailure
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import java.io.Closeable

internal fun releasingWithoutThrowing(release: () -> Unit) {
    try {
        release()
    } catch (ignoredFailureOfAConnectionThatBreaksItsContract: Throwable) {
    }
}

internal class SessionEnding(
    private val connection: ByteConnection,
    private val outbound: Channel<ByteArray>,
    private val inbound: Channel<Record>,
) {
    private val completion = CompletableDeferred<SessionFailure>()
    val reason: Deferred<SessionFailure> get() = completion
    private var endedBy: SessionFailure? = null

    @Volatile
    var reading: Job? = null

    @Volatile
    var isWithdrawn = false
        private set

    fun end(failure: SessionFailure) = finish(failure, isDroppingReceived = false)

    fun endDroppingReceived(failure: SessionFailure) = finish(failure, isDroppingReceived = true)

    fun endUnlessEnded() {
        if (synchronized(this) { endedBy == null }) endDroppingReceived(SessionFailure.ClosedLocally)
    }

    fun abortWithoutThrowing() =
        releasingWithoutThrowing {
            Closeable(connection::close).use { connection.abortAndUnblockWithoutThrowing() }
        }

    private fun finish(
        failure: SessionFailure,
        isDroppingReceived: Boolean,
    ) {
        if (isDroppingReceived) isWithdrawn = true
        reading?.cancel()
        val first = decidedOn(failure)
        abortWithoutThrowing()
        outbound.cancel()
        if (isDroppingReceived) inbound.cancel() else inbound.close()
        completion.complete(first)
    }

    private fun decidedOn(failure: SessionFailure): SessionFailure =
        synchronized(this) { endedBy ?: failure.also { first -> endedBy = first } }
}
