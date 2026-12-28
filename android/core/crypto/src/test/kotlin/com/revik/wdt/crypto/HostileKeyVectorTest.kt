package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class HostileKeyVectorTest {
    @Test
    fun `produces every outcome of the hostile public keys`() {
        val cases = noiseCases("hostile-public-keys.json").groupBy { case -> case.requireString("kind") }

        assertEquals(
            mapOf("diffieHellman" to 20, "handshake" to 68),
            cases.mapValues { entry -> entry.value.size },
        )
        cases.getValue("diffieHellman").forEach { case -> assertDiffieHellman(case) }
        cases.getValue("handshake").forEach { case -> assertHostileHandshake(case) }
    }

    private fun assertDiffieHellman(case: JsonObject) {
        val keyPair = X25519KeyPair.fromPrivateKey(case.bytes("privateKeyHex"))
        val agree = { CheckedX25519().sharedSecret(keyPair, case.bytes("publicKeyHex")) }

        if (case.requireString("expectedOutcome") == "accepted") {
            assertEquals(case.requireString("expectedSharedSecretHex"), agree().hex())
        } else {
            val failure = assertFailsWith<CryptoException> { agree() }.failure
            assertEquals(case.requireString("expectedFailureKind"), failure.wireName)
        }
    }

    private fun assertHostileHandshake(case: JsonObject) {
        val roleName = case.requireString("role")
        val side = vectorSide(case, roleName, case.bytes("prologueHex"))
        var failingStep = ""

        val failure =
            assertFailsWith<CryptoException> {
                HandshakeMessage.entries.forEach { message ->
                    val isWrite = (message == HandshakeMessage.SECOND) != (roleName == "initiator")
                    failingStep = "${if (isWrite) "write" else "read"} ${message.ordinal + 1}"
                    if (isWrite) assertWrite(case, side, message) else read(case, side, message)
                }
            }

        val expectedStep =
            "${case.requireString("expectedFailingOperation")} ${case.requireInteger("expectedFailingMessage")}"
        assertEquals(expectedStep, failingStep)
        assertEquals(case.requireString("expectedFailureKind"), failure.failure.wireName)
        val tokenOrder = listOf("ee", "es", "se")
        assertEquals(
            tokenOrder.indexOf(case.requireString("expectedFailingToken")) + 1,
            side.diffieHellman.operationCount,
        )
        assertUnusable(side)
    }

    private fun assertWrite(
        case: JsonObject,
        side: Side,
        message: HandshakeMessage,
    ) {
        val sent = side.perform(message)
        val name = if (message == HandshakeMessage.FIRST) "sentMessageOneHex" else "sentMessageTwoHex"
        assertEquals(case.requireString(name), sent.hex())
    }

    private fun read(
        case: JsonObject,
        side: Side,
        message: HandshakeMessage,
    ) {
        val isHostile = message.ordinal + 1L == case.requireInteger("receivedMessageNumber")
        side.perform(message, case.bytes(if (isHostile) "receivedMessageHex" else "receivedMessageOneHex"))
    }
}
