package com.revik.wdt.spike.s4.support

import com.revik.wdt.spike.s4.control.CommandOutcome
import kotlin.test.assertEquals
import kotlin.test.assertTrue

object OutcomeAssertions {
    private const val SECURITY_EXCEPTION = "java.lang.SecurityException"

    fun assertNotAvailable(outcome: CommandOutcome) {
        assertTrue(outcome is CommandOutcome.NotAvailable, "expected not available but ${outcome.describe()}")
    }

    fun assertDeniedFor(
        outcome: CommandOutcome,
        permission: String,
    ) {
        assertTrue(outcome is CommandOutcome.Threw, "expected a SecurityException but ${outcome.describe()}")
        val threw = outcome as CommandOutcome.Threw
        assertEquals(SECURITY_EXCEPTION, threw.exceptionClassName)
        assertTrue(threw.exceptionMessage.orEmpty().contains(permission), "message names ${threw.exceptionMessage}")
    }

    fun assertReturned(
        outcome: CommandOutcome,
        value: String,
    ) {
        assertEquals(CommandOutcome.Returned(value), outcome)
    }
}
