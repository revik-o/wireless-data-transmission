package com.revik.wdt.spike.s2.support

object AttemptOutcome {
    fun of(action: () -> Unit): String =
        try {
            action()
            "ok"
        } catch (throwable: Throwable) {
            "${throwable.javaClass.name}: ${throwable.message}"
        }
}
