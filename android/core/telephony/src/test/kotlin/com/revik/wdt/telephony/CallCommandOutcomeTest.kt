package com.revik.wdt.telephony

import kotlin.test.Test
import kotlin.test.assertEquals

class CallCommandOutcomeTest {
    @Test
    fun `unsupported outcome uses the wire value from the calls feature`() {
        assertEquals("unsupported", CallCommandOutcome.Unsupported.wireValue)
    }
}
