package com.revik.wdt.session

interface MonotonicClock {
    fun milliseconds(): Long

    suspend fun awaitMilliseconds(instant: Long)
}
