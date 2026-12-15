package com.revik.wdt.spike.s4.support

import android.content.Context
import com.revik.wdt.spike.s4.observation.CallObservationLog
import com.revik.wdt.spike.s4.observation.CallObservationSource
import com.revik.wdt.spike.s4.observation.CallObserverHost
import com.revik.wdt.spike.s4.service.CallObserverService
import kotlin.test.assertTrue

class ObserverSession(
    private val context: Context,
) {
    fun start(): Map<CallObservationSource, String> {
        CallObservationLog.clear()
        CallObserverService.start(context)
        val registered = CallObservationLog.awaitRegistrationCount(CallObserverHost.expectedRegistrationCount(), REGISTRATION_TIMEOUT_MILLISECONDS)
        assertTrue(registered, "the observer service did not report its registrations")
        Thread.sleep(SETTLE_MILLISECONDS)
        val registrations = CallObservationLog.registrationsSnapshot()
        registrations.forEach { (source, outcome) -> ProbeLog.line("registration $source -> $outcome") }
        return registrations
    }

    fun stop() {
        CallObserverService.stop(context)
        Thread.sleep(SETTLE_MILLISECONDS)
    }

    fun logObservations(label: String) {
        CallObservationLog.observationsSnapshot().forEach { observation -> ProbeLog.line("$label observed $observation") }
    }

    companion object {
        private const val REGISTRATION_TIMEOUT_MILLISECONDS = 10000L
        private const val SETTLE_MILLISECONDS = 1000L
    }
}
