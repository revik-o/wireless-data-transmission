package com.revik.wdt.spike.s4.observation

data class CallObservation(
    val source: CallObservationSource,
    val state: CallState,
    val number: String?,
)
