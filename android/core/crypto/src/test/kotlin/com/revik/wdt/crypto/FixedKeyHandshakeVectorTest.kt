package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals

class FixedKeyHandshakeVectorTest {
    @Test
    fun `reproduces the fixed key handshakes`() {
        val cases = noiseCases("handshakes.json")

        assertEquals(6, cases.size)
        cases.forEach { case -> assertHandshake(case) }
    }

    private fun assertHandshake(case: JsonObject) {
        val prologue =
            HandshakePrologue.compose(case.bytes("initiatorPreambleHex"), case.bytes("responderPreambleHex")).bytes
        val exchange =
            Exchange(
                vectorSide(case, "initiator", prologue),
                vectorSide(case, "responder", prologue),
            ).run(payload = case.bytes("connectionIntentPayloadHex"))

        assertEquals(case.requireString("prologueHex"), prologue.hex())
        assertEquals(
            listOf("messageOneHex", "messageTwoHex", "messageThreeHex").map { name -> case.requireString(name) },
            exchange.messages.map { message -> message.hex() },
        )
        assertContentEquals(case.bytes("connectionIntentPayloadHex"), exchange.receivedPayload)
        val initiator = exchange.initiator.handshake.split()
        val responder = exchange.responder.handshake.split()
        listOf(initiator, responder).forEach { result ->
            assertEquals(case.requireString("handshakeHashHex"), result.handshakeHash.hex())
            assertEquals(case.requireString("sasCode"), result.sasCode().digits)
        }
        assertEquals(case.requireString("initiatorSendKeyHex"), initiator.transportKeys.sendKeyReference().hex())
        assertEquals(case.requireString("initiatorSendKeyHex"), responder.transportKeys.receiveKeyReference().hex())
        assertEquals(case.requireString("responderSendKeyHex"), responder.transportKeys.sendKeyReference().hex())
        assertEquals(case.requireString("responderSendKeyHex"), initiator.transportKeys.receiveKeyReference().hex())
        assertEquals(case.requireString("responderDeviceFingerprint"), initiator.remoteFingerprint.text)
        assertEquals(case.requireString("initiatorDeviceFingerprint"), responder.remoteFingerprint.text)
        assertEquals(case.requireString("responderStaticPublicKeyHex"), initiator.remoteStaticPublicKey.hex())
        assertEquals(case.requireString("initiatorStaticPublicKeyHex"), responder.remoteStaticPublicKey.hex())
    }
}
