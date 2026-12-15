package com.revik.wdt.spike.s4.control

sealed class CommandOutcome {
    data class Returned(val value: String) : CommandOutcome()

    data class Threw(val exceptionClassName: String, val exceptionMessage: String?) : CommandOutcome()

    data class NotAvailable(val reason: String) : CommandOutcome()

    fun describe(): String =
        when (this) {
            is Returned -> "returned $value"
            is Threw -> "threw $exceptionClassName: $exceptionMessage"
            is NotAvailable -> "not available: $reason"
        }

    companion object {
        fun capture(action: () -> String): CommandOutcome =
            try {
                Returned(action())
            } catch (exception: Exception) {
                Threw(exception.javaClass.name, exception.message)
            }
    }
}
