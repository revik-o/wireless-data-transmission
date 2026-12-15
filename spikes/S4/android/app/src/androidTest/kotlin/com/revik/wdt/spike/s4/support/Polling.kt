package com.revik.wdt.spike.s4.support

object Polling {
    private const val POLL_MILLISECONDS = 100L

    fun until(
        timeoutMilliseconds: Long,
        condition: () -> Boolean,
    ): Boolean {
        val deadline = System.currentTimeMillis() + timeoutMilliseconds
        while (System.currentTimeMillis() < deadline) {
            if (condition()) {
                return true
            }
            Thread.sleep(POLL_MILLISECONDS)
        }
        return condition()
    }
}
