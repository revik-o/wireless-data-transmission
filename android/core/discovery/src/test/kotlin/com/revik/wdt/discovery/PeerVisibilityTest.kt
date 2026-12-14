package com.revik.wdt.discovery

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class PeerVisibilityTest {
    @Test
    fun `hidden visibility sends no announcement and has no wire value`() {
        assertFalse(PeerVisibility.Hidden.isAnnouncing)
        assertNull(PeerVisibility.Hidden.wireValue)
    }

    @Test
    fun `trusted only visibility announces with the wire value from the protocol`() {
        assertTrue(PeerVisibility.TrustedOnly.isAnnouncing)
        assertEquals("trustedOnly", PeerVisibility.TrustedOnly.wireValue)
    }
}
