package com.revik.wdt.crypto

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class HandshakeRulesTest {
    private val preamble = ByteArray(8) { 1 }
    private val prologue = HandshakePrologue.compose(preamble, preamble)

    @Test
    fun thePublicHandshakesCompleteAndAgreeOnTheCode() {
        val initiatorKeyPair = StaticKeyPair.generate()
        val responderKeyPair = StaticKeyPair.generate()
        val initiator = InitiatorHandshake.start(initiatorKeyPair, prologue)
        val responder = ResponderHandshake.start(responderKeyPair, prologue)

        responder.readFirstMessage(initiator.writeFirstMessage())
        val responderFingerprint = initiator.readSecondMessage(responder.writeSecondMessage())
        responder.readThirdMessage(initiator.writeThirdMessage(controlPayload))

        assertEquals(responderKeyPair.fingerprint, responderFingerprint)
        val (initiatorCode, responderCode) = exchangedCodes(initiator.split(), responder.split())
        assertEquals(initiatorCode, responderCode)
    }

    @Test
    fun aDifferentPrologueFailsAtTheSecondMessage() {
        val otherPrologue = HandshakePrologue.compose(preamble, ByteArray(8) { 2 })
        val initiator = InitiatorHandshake.start(StaticKeyPair.generate(), prologue)
        val responder = ResponderHandshake.start(StaticKeyPair.generate(), otherPrologue)
        responder.readFirstMessage(initiator.writeFirstMessage())
        val second = responder.writeSecondMessage()

        assertCryptoFailure(CryptoFailure.HANDSHAKE_DECRYPTION_FAILED) { initiator.readSecondMessage(second) }
    }

    @Test
    fun everyHandshakeHasItsOwnEphemeralKey() {
        val keyPair = StaticKeyPair.generate()
        val first = InitiatorHandshake.start(keyPair, prologue).writeFirstMessage()
        val second = InitiatorHandshake.start(keyPair, prologue).writeFirstMessage()

        assertFalse(first.contentEquals(second))
    }

    @Test
    fun checksTheMessageThreePayloadLimitBeforeEncrypting() {
        listOf(1, 256).forEach { length -> Exchange().run(payload = ByteArray(length)) }
        listOf(0, 257).forEach { length ->
            val initiator = Exchange().run(messageCount = 2).initiator

            assertWiped(initiator) {
                assertCryptoFailure(CryptoFailure.HANDSHAKE_MESSAGE_LENGTH) {
                    initiator.perform(HandshakeMessage.THIRD, ByteArray(length))
                }
            }

            assertEquals(2, initiator.diffieHellman.operationCount)
        }
    }

    @Test
    fun refusesEveryStepOutOfOrderAndEveryLaterCall() {
        val misuses =
            listOf<() -> Any>(
                { Side(NoiseRole.INITIATOR).perform(HandshakeMessage.SECOND, ByteArray(96)) },
                { Side(NoiseRole.RESPONDER).perform(HandshakeMessage.SECOND) },
                { Exchange().run(messageCount = 1).initiator.perform(HandshakeMessage.FIRST) },
                {
                    Exchange()
                        .run(messageCount = 2)
                        .initiator.handshake
                        .split()
                },
                { Exchange().run().initiator.perform(HandshakeMessage.THIRD, controlPayload) },
                {
                    val handshake = Exchange().run().responder.handshake
                    handshake.split()
                    handshake.split()
                },
            )

        misuses.forEach { misuse -> assertCryptoFailure(CryptoFailure.HANDSHAKE_OUT_OF_ORDER, misuse) }
        val side = Side(NoiseRole.INITIATOR)
        assertFailsWith<CryptoException> { side.handshake.split() }
        assertFailsWith<CryptoException> { side.perform(HandshakeMessage.FIRST) }
    }

    @Test
    fun showsTheRemoteStaticKeyOnlyAfterReceivingThatKey() {
        val early = Exchange().run(messageCount = 1)
        val middle = Exchange().run(messageCount = 2)
        val complete = Exchange().run()

        assertNull(early.initiator.handshake.remoteStaticPublicKey())
        assertNotNull(middle.initiator.handshake.remoteStaticPublicKey()).fill(0)
        assertContentEquals(
            middle.responder.staticKeyPair.publicKey,
            middle.initiator.handshake.remoteStaticPublicKey(),
        )
        assertNull(middle.responder.handshake.remoteStaticPublicKey())
        assertNotNull(complete.responder.handshake.remoteStaticPublicKey())
    }

    @Test
    fun wipesKeysAfterClose() {
        val initiator = Exchange().run(messageCount = 2).initiator

        assertWiped(initiator) { initiator.handshake.close() }
    }

    @Test
    fun wipesKeysAfterAFailedMessage() {
        val responder = Exchange().run(messageCount = 2).responder

        assertWiped(responder) {
            assertFailsWith<CryptoException> { responder.perform(HandshakeMessage.THIRD, ByteArray(96)) }
        }
    }

    @Test
    fun wipesKeysAfterSplitAndTheTransportKeysAfterClose() {
        val initiator = Exchange().run().initiator
        var result: HandshakeResult? = null

        assertWiped(initiator) { result = initiator.handshake.split() }

        val transportKeys = assertNotNull(result).transportKeys
        assertNotNull(result).close()
        assertCryptoFailure(CryptoFailure.CLOSED) { transportKeys.takeCiphers() }
    }

    @Test
    fun closingAHandshakeResultWipesBothTransportKeys() {
        val secrets = listOf(ByteArray(KEY_LENGTH_BYTES) { 1 }, ByteArray(KEY_LENGTH_BYTES) { 2 })
        val result = resultWith(NoiseRole.INITIATOR, transportKeys = TransportKeys(secrets.first(), secrets.last()))
        secrets.forEach { secret -> assertFalse(secret.isWiped()) }

        result.close()

        secrets.forEach { secret -> assertTrue(secret.isWiped()) }
    }

    private fun assertWiped(
        side: Side,
        action: () -> Unit,
    ) {
        side.secrets.forEach { secret -> assertFalse(secret.isWiped()) }

        action()

        side.secrets.forEach { secret -> assertTrue(secret.isWiped()) }
        assertTrue(side.diffieHellman.sharedSecrets.all { secret -> secret.isWiped() })
    }
}
