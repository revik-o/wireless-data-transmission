package com.revik.wdt.session.opened

import com.revik.wdt.session.MonotonicClock
import kotlinx.coroutines.flow.MutableStateFlow

internal class SilenceClock(
    private val clock: MonotonicClock,
) {
    private val startedAt = MutableStateFlow<Long?>(clock.milliseconds())

    val startedAtMilliseconds: Long? get() = startedAt.value

    @Volatile
    var isDeliveryBlocked = false
        private set

    fun restart() {
        isDeliveryBlocked = false
        startedAt.value = clock.milliseconds()
    }

    fun pause() {
        startedAt.value = null
    }

    fun blockDelivery() {
        pause()
        isDeliveryBlocked = true
    }
}
