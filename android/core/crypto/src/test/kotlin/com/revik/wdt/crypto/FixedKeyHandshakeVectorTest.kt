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
        }
        assertExchangeOfEachRole(case.bytes("handshakeHashHex"), initiator, responder)
        assertEquals(case.requireString("initiatorSendKeyHex"), initiator.transportKeys.sendKeyReference().hex())
        assertEquals(case.requireString("initiatorSendKeyHex"), responder.transportKeys.receiveKeyReference().hex())
        assertEquals(case.requireString("responderSendKeyHex"), responder.transportKeys.sendKeyReference().hex())
        assertEquals(case.requireString("responderSendKeyHex"), initiator.transportKeys.receiveKeyReference().hex())
        assertEquals(case.requireString("responderDeviceFingerprint"), initiator.remoteFingerprint.text)
        assertEquals(case.requireString("initiatorDeviceFingerprint"), responder.remoteFingerprint.text)
        assertEquals(case.requireString("responderStaticPublicKeyHex"), initiator.remoteStaticPublicKey.hex())
        assertEquals(case.requireString("initiatorStaticPublicKeyHex"), responder.remoteStaticPublicKey.hex())
    }

    private fun assertExchangeOfEachRole(
        handshakeHash: ByteArray,
        initiatorResult: HandshakeResult,
        responderResult: HandshakeResult,
    ) {
        val responderNonce = nonceOf(0x5a)
        val initiatorNonce = nonceOf(0xa5)
        val commitment = expectedCommitment(handshakeHash, responderNonce)
        val code = expectedCode(handshakeHash, responderNonce, initiatorNonce)

        val responder = responderResult.startSasExchangeWith(FixedRandom(responderNonce)) as SasResponder
        val initiator = initiatorResult.startSasExchangeWith(FixedRandom(initiatorNonce)) as SasInitiator
        val awaitingReveal = initiator.acceptCommitment(commitment)

        assertContentEquals(commitment, responder.commitment)
        assertEquals(code, responder.reveal(initiatorNonce).code.digits)
        assertContentEquals(initiatorNonce, awaitingReveal.initiatorNonce)
        assertEquals(code, awaitingReveal.checkReveal(responderNonce).digits)
        assertContentEquals(handshakeHash, initiatorResult.handshakeHash)
        assertContentEquals(handshakeHash, responderResult.handshakeHash)
    }
}
