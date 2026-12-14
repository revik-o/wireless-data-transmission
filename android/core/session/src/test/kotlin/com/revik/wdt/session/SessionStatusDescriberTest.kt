package com.revik.wdt.session

import com.revik.wdt.protocol.ProtocolVersion
import kotlin.test.Test
import kotlin.test.assertEquals

class SessionStatusDescriberTest {
    private val sessionStatusDescriber = SessionStatusDescriber()

    @Test
    fun `describes an idle session`() {
        assertEquals("Session idle", sessionStatusDescriber.describe(SessionStatus.Idle))
    }

    @Test
    fun `describes an established session with the peer name and protocol version`() {
        val sessionStatus = SessionStatus.Established(peerName = "Laptop", protocolVersion = ProtocolVersion.current)

        assertEquals("Connected to Laptop with protocol 1", sessionStatusDescriber.describe(sessionStatus))
    }

    @Test
    fun `describes several statuses in one line`() {
        val sessionStatuses = listOf(SessionStatus.Idle, SessionStatus.Connecting(peerName = "Phone"))

        assertEquals("Session idle; Connecting to Phone", sessionStatusDescriber.describeAll(sessionStatuses))
    }
}
