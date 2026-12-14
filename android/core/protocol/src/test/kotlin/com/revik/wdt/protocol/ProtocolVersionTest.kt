package com.revik.wdt.protocol

import kotlin.test.Test
import kotlin.test.assertEquals

class ProtocolVersionTest {
    @Test
    fun `current protocol version is the one defined by the protocol specification`() {
        assertEquals(1, ProtocolVersion.current.number)
    }
}
