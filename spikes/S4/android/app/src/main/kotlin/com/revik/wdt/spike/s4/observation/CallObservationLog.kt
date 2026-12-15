package com.revik.wdt.spike.s4.observation

import android.util.Log
import java.util.concurrent.TimeUnit
import java.util.concurrent.locks.ReentrantLock
import kotlin.concurrent.withLock

object CallObservationLog {
    private const val LOG_TAG = "S4"
    private val lock = ReentrantLock()
    private val changed = lock.newCondition()
    private val observations = ArrayList<CallObservation>()
    private val registrations = LinkedHashMap<CallObservationSource, String>()

    fun clear() =
        lock.withLock {
            observations.clear()
            registrations.clear()
        }

    fun recordObservation(observation: CallObservation) =
        lock.withLock {
            Log.i(LOG_TAG, "observation $observation")
            observations.add(observation)
            changed.signalAll()
        }

    fun recordRegistration(
        source: CallObservationSource,
        outcome: String,
    ) = lock.withLock {
        Log.i(LOG_TAG, "registration $source $outcome")
        registrations[source] = outcome
        changed.signalAll()
    }

    fun observationsSnapshot(): List<CallObservation> = lock.withLock { observations.toList() }

    fun registrationsSnapshot(): Map<CallObservationSource, String> = lock.withLock { LinkedHashMap(registrations) }

    fun awaitObservation(
        timeoutMilliseconds: Long,
        skippedObservationCount: Int = 0,
        predicate: (CallObservation) -> Boolean,
    ): CallObservation? =
        lock.withLock {
            var remainingNanoseconds = TimeUnit.MILLISECONDS.toNanos(timeoutMilliseconds)
            var match = observations.drop(skippedObservationCount).firstOrNull { observation -> predicate(observation) }
            while (match == null && remainingNanoseconds > 0) {
                remainingNanoseconds = changed.awaitNanos(remainingNanoseconds)
                match = observations.drop(skippedObservationCount).firstOrNull { observation -> predicate(observation) }
            }
            match
        }

    fun awaitRegistrationCount(
        expectedCount: Int,
        timeoutMilliseconds: Long,
    ): Boolean =
        lock.withLock {
            var remainingNanoseconds = TimeUnit.MILLISECONDS.toNanos(timeoutMilliseconds)
            while (registrations.size < expectedCount && remainingNanoseconds > 0) {
                remainingNanoseconds = changed.awaitNanos(remainingNanoseconds)
            }
            registrations.size >= expectedCount
        }
}
