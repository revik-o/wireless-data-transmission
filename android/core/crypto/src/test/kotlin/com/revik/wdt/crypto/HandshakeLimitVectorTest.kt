package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

class HandshakeLimitVectorTest {
    @Test
    fun `refuses tampered messages and wrong frame lengths`() {
        val cases = noiseCases("handshake-limits.json").groupBy { case -> case.requireString("kind") }

        assertEquals(
            mapOf(
                "preamble" to 23,
                "deadline" to 19,
                "deviceHelloVersion" to 3,
                "handshakeFrameLength" to 13,
                "tamperedMessage" to 16,
            ),
            cases.mapValues { entry -> entry.value.size },
        )
        cases.getValue("handshakeFrameLength").forEach { case -> assertFrameLength(case) }
        cases.getValue("tamperedMessage").forEach { case -> assertTampered(case) }
    }

    private fun assertFrameLength(case: JsonObject) {
        val number = case.requireInteger("messageNumber").toInt()
        val length = case.requireInteger("frameLength").toInt()
        val message = HandshakeMessage.entries[number - 1]
        if (case.requireString("expected") == "valid") {
            assertTrue(length in message.lengthBytes)
            return
        }
        val exchange = Exchange().run(messageCount = number - 1)
        val reader = if (message == HandshakeMessage.SECOND) exchange.initiator else exchange.responder
        val operationCount = reader.diffieHellman.operationCount

        val failure = assertFailsWith<CryptoException> { reader.perform(message, ByteArray(length)) }.failure

        assertTrue(length !in message.lengthBytes)
        assertEquals(case.requireString("expected"), failure.wireName)
        assertEquals(operationCount, reader.diffieHellman.operationCount)
        assertUnusable(reader)
    }

    private fun assertTampered(case: JsonObject) {
        val isInitiator = case.requireString("reader") == "initiator"
        val side = vectorSide(case, case.requireString("reader"), case.bytes("prologueHex"))
        if (isInitiator) {
            side.perform(HandshakeMessage.FIRST)
        } else {
            side.perform(HandshakeMessage.FIRST, case.bytes("receivedMessageOneHex"))
            side.perform(HandshakeMessage.SECOND)
        }
        val message = HandshakeMessage.entries[case.requireInteger("receivedMessageNumber").toInt() - 1]

        val failure =
            assertFailsWith<CryptoException> { side.perform(message, case.bytes("receivedMessageHex")) }.failure

        assertEquals(case.requireString("expected"), failure.wireName, case.requireString("name"))
        assertUnusable(side)
    }
}
