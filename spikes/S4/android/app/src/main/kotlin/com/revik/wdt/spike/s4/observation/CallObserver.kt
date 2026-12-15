package com.revik.wdt.spike.s4.observation

interface CallObserver {
    val source: CallObservationSource

    fun start(): String

    fun stop()

    companion object {
        const val REGISTERED_OUTCOME = "registered"
    }
}
