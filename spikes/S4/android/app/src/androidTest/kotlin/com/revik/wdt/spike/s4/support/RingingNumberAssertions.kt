package com.revik.wdt.spike.s4.support

import android.os.Build
import com.revik.wdt.spike.s4.observation.CallObservationSource
import com.revik.wdt.spike.s4.observation.CallState
import kotlin.test.assertEquals
import kotlin.test.assertTrue

object RingingNumberAssertions {
    fun assertRingingNumbers(
        listenerNumber: String,
        broadcastNumbers: List<String?>,
    ) {
        assertEquals(
            listOf<String?>(listenerNumber),
            ObservationQueries.numbersWhile(CallObservationSource.PHONE_STATE_LISTENER, CallState.RINGING),
        )
        assertEquals(
            broadcastNumbers.sortedBy { number -> number.orEmpty() },
            ObservationQueries.numbersWhile(CallObservationSource.PHONE_STATE_BROADCAST, CallState.RINGING)
                .sortedBy { number -> number.orEmpty() },
        )
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            assertEquals(
                listOf<String?>(null),
                ObservationQueries.numbersWhile(CallObservationSource.TELEPHONY_CALLBACK, CallState.RINGING),
            )
        }
    }

    fun assertEveryRegisteredSourceSawTheWholeCall() {
        val sources = ObservationQueries.registeredSources()
        assertTrue(sources.isNotEmpty(), "no observer registered")
        sources.forEach { source ->
            val states = ObservationQueries.statesOf(source)
            assertTrue(states.containsAll(listOf(CallState.RINGING, CallState.OFFHOOK, CallState.IDLE)), "$source saw $states")
        }
    }
}
