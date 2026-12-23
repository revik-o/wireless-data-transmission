package com.revik.wdt.protocol.identity

import com.revik.wdt.protocol.intent.ConnectionIntent
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals

class PairingTokenTest {
    private val text = "JBSWY3DPEHPK3PXPJBSWY3DPEE"

    @Test
    fun `tokens are equal only when every character is equal`() {
        val token = PairingToken.parse(text)

        assertEquals(token, PairingToken.parse(text))
        assertEquals(token.hashCode(), PairingToken.parse(text).hashCode())
        assertNotEquals(token, PairingToken.parse("K" + text.drop(1)))
        assertNotEquals(token, PairingToken.parse(text.dropLast(1) + "A"))
    }

    @Test
    fun `the text of a token never appears in a printed value`() {
        val token = PairingToken.parse(text)

        listOf(token, ConnectionIntent.Control(token)).forEach { value ->
            assertFalse(value.toString().contains(text), value.toString())
        }
    }
}
