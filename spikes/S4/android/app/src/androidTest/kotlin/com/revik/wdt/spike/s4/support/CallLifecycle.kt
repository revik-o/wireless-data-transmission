package com.revik.wdt.spike.s4.support

import com.revik.wdt.spike.s4.observation.CallObservationLog
import com.revik.wdt.spike.s4.observation.CallObservationSource
import com.revik.wdt.spike.s4.observation.CallState
import kotlin.test.assertTrue

class CallLifecycle(
    private val simulator: CallSimulator,
) {
    fun runRingAnswerHangUp() {
        simulator.incomingCall()
        assertTrue(awaitAnyState(CallState.RINGING), "no RINGING state was observed")
        simulator.acceptOnPhone()
        assertTrue(awaitAnyState(CallState.OFFHOOK), "no OFFHOOK state was observed")
        val observationCountBeforeHangUp = CallObservationLog.observationsSnapshot().size
        simulator.cancel()
        assertTrue(
            awaitAnyState(CallState.IDLE, observationCountBeforeHangUp),
            "no IDLE state was observed after the hang up",
        )
        assertTrue(awaitEverySourceIdle(), "not every observer ended in IDLE")
    }

    fun awaitAnyState(
        state: CallState,
        skippedObservationCount: Int = 0,
        timeoutMilliseconds: Long = CallSimulator.DEFAULT_TIMEOUT_MILLISECONDS,
    ): Boolean =
        CallObservationLog.awaitObservation(timeoutMilliseconds, skippedObservationCount) { observation ->
            observation.state == state
        } != null

    fun awaitStateFrom(
        source: CallObservationSource,
        state: CallState,
        skippedObservationCount: Int,
        timeoutMilliseconds: Long = CallSimulator.DEFAULT_TIMEOUT_MILLISECONDS,
    ): Boolean =
        CallObservationLog.awaitObservation(timeoutMilliseconds, skippedObservationCount) { observation ->
            observation.source == source && observation.state == state
        } != null

    fun awaitEverySourceIdle(timeoutMilliseconds: Long = CallSimulator.DEFAULT_TIMEOUT_MILLISECONDS): Boolean =
        Polling.until(timeoutMilliseconds) {
            ObservationQueries.registeredSources().all { source ->
                ObservationQueries.statesOf(source).lastOrNull() == CallState.IDLE
            }
        }
}
