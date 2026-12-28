package com.revik.wdt.protocol.message

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull

class SasValueTest {
    private val bytes = ByteArray(32) { index -> (index * 9).toByte() }
    private val text = "0009121b242d363f48515a636c757e879099a2abb4bdc6cfd8e1eaf3fc050e17"

    @Test
    fun `writes and reads every byte as two lowercase hex characters`() {
        val value = SasValue.fromBytes(bytes)

        assertEquals(text, value.text)
        assertContentEquals(bytes, requireNotNull(SasValue.parse(text)).bytes)
        assertEquals(SasValue.parse(text), value)
    }

    @Test
    fun `refuses other lengths and characters`() {
        listOf(text.dropLast(1), "${text}0", text.uppercase()).forEach { wrong -> assertNull(SasValue.parse(wrong)) }
        listOf(31, 33).forEach { length ->
            assertFailsWith<IllegalArgumentException> { SasValue.fromBytes(ByteArray(length)) }
        }
    }

    @Test
    fun `shows no value in its text or in the text of a message of the exchange`() {
        val value = SasValue.fromBytes(bytes)
        val shown = listOf(value, SasCommitment(value), SasNonce(value), SasReveal(value)).map { item -> "$item" }

        assertEquals(
            listOf(
                "SasValue(redacted)",
                "ControlMessage(type=sasCommitment)",
                "ControlMessage(type=sasNonce)",
                "ControlMessage(type=sasReveal)",
            ),
            shown,
        )
    }
}
