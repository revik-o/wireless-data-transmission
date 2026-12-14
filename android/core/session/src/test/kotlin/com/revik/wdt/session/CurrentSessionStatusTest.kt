package com.revik.wdt.session

import kotlin.test.Test
import kotlin.test.assertEquals

class CurrentSessionStatusTest {
    private val currentSessionStatus = CurrentSessionStatus()

    @Test
    fun `status is idle before anything is reported`() {
        assertEquals(SessionStatus.Idle, currentSessionStatus.status.value)
    }

    @Test
    fun `reported status replaces the current status`() {
        val connecting = SessionStatus.Connecting(peerName = "Laptop")

        currentSessionStatus.report(connecting)

        assertEquals(connecting, currentSessionStatus.status.value)
    }
}
