package com.revik.wdt.session.handshake

import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import java.io.Closeable

internal class AttemptOwnership(
    private val connection: ByteConnection,
) {
    private val lock = Any()
    private val owned = mutableListOf<Closeable>()
    private var abandonedFor: SessionFailure? = null
    private var decided: SessionFailure? = null
    private var abortFailure: Throwable? = null
    private var isResetWithheld = false
    private var isCompleted = false

    val ownedResources: List<Closeable> get() = synchronized(lock) { owned.toList() }

    fun <R : Closeable> owning(resource: R): R {
        synchronized(lock) {
            owned.add(resource)
            abandonedFor?.let { failure ->
                resource.close()
                throw SessionException(failure)
            }
        }
        return resource
    }

    fun dispose(resource: Closeable) {
        synchronized(lock) { owned.remove(resource) }
        resource.close()
    }

    fun ensureOpen() {
        synchronized(lock) { abandonedFor }?.let { failure -> throw SessionException(failure) }
    }

    fun decide(refusal: SessionFailure) =
        synchronized(lock) {
            ensureOpen()
            decided = refusal
        }

    fun withholdReset() =
        synchronized(lock) {
            ensureOpen()
            isResetWithheld = true
        }

    fun complete(requireInTime: () -> Unit) =
        synchronized(lock) {
            ensureOpen()
            requireInTime()
            isCompleted = true
        }

    fun reasonFor(failure: SessionFailure): SessionFailure = synchronized(lock) { decided ?: abandonedFor } ?: failure

    fun end() {
        abandon(SessionFailure.ClosedLocally)
        if (synchronized(lock) { isResetWithheld }) connection.close()
        synchronized(lock) { abortFailure }?.let { thrown -> throw thrown }
    }

    fun abandon(failure: SessionFailure) {
        val isResetting: Boolean
        val resources =
            synchronized(lock) {
                if (isCompleted) return
                if (abandonedFor == null) abandonedFor = failure
                isResetting = !isResetWithheld
                ownedResources
            }
        if (isResetting) reset()
        resources.forEach { resource -> resource.close() }
    }

    private fun reset() {
        val thrown =
            runCatching {
                Closeable(connection::close).use { connection.abortAndUnblockWithoutThrowing() }
            }.exceptionOrNull()
        synchronized(lock) { abortFailure = abortFailure ?: thrown }
    }
}
