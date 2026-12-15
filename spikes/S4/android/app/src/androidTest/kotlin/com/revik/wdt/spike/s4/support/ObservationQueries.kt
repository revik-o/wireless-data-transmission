package com.revik.wdt.spike.s4.support

import com.revik.wdt.spike.s4.observation.CallObservation
import com.revik.wdt.spike.s4.observation.CallObservationLog
import com.revik.wdt.spike.s4.observation.CallObservationSource
import com.revik.wdt.spike.s4.observation.CallObserver
import com.revik.wdt.spike.s4.observation.CallState

object ObservationQueries {
    fun registeredSources(): Set<CallObservationSource> =
        CallObservationLog.registrationsSnapshot()
            .filterValues { outcome -> outcome == CallObserver.REGISTERED_OUTCOME }
            .keys

    fun statesOf(source: CallObservationSource): List<CallState> = from(source).map { observation -> observation.state }

    fun numbersWhile(
        source: CallObservationSource,
        state: CallState,
    ): List<String?> =
        from(source).filter { observation -> observation.state == state }.map { observation -> observation.number }

    fun from(source: CallObservationSource): List<CallObservation> =
        CallObservationLog.observationsSnapshot().filter { observation -> observation.source == source }
}
