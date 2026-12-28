package com.revik.wdt.crypto

import java.security.SecureRandom
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse

class SasMiddleDeviceTest {
    @Test
    fun `as initiator towards a responder an attacker gets no code before its nonce is fixed`() {
        val first = SasResponder(sessionHash, FixedRandom(nonceOf(7)))
        val second = SasResponder(sessionHash, FixedRandom(nonceOf(7)))

        val firstOpening = first.reveal(nonceOf(0xaa))
        val secondOpening = second.reveal(nonceOf(0xbb))

        assertContentEquals(first.commitment, second.commitment)
        assertFalse(firstOpening.code.digits == secondOpening.code.digits)
    }

    @Test
    fun `as responder towards an initiator an attacker commits before that nonce is drawn`() {
        val randomSource = FixedRandom(nonceOf(0x5c))
        val initiator = SasInitiator(sessionHash, randomSource)
        assertEquals(0, randomSource.drawn.size)

        val awaitingReveal = initiator.acceptCommitment(ByteArray(KEY_LENGTH_BYTES))

        assertEquals(1, randomSource.drawn.size)
        assertContentEquals(nonceOf(0x5c), awaitingReveal.initiatorNonce)
    }

    @Test
    fun `as responder an attacker cannot open another value after seeing the nonce of the initiator`() {
        repeat(256) { attempt ->
            val commitment = SasResponder(sessionHash, SecureRandom()).commitment
            val awaitingReveal = SasInitiator(sessionHash, SecureRandom()).acceptCommitment(commitment)

            assertCryptoFailure(CryptoFailure.SAS_COMMITMENT_MISMATCH) {
                awaitingReveal.checkReveal(nonceOf(attempt))
            }
        }
    }

    @Test
    fun `between two devices an attacker cannot carry a commitment and reveal across sessions`() {
        listOf(sessionHash to otherSessionHash, otherSessionHash to sessionHash).forEach { (source, target) ->
            val responder = SasResponder(source, SecureRandom())
            val awaitingReveal = SasInitiator(target, SecureRandom()).acceptCommitment(responder.commitment)
            val opening = responder.reveal(awaitingReveal.initiatorNonce)

            assertCryptoFailure(CryptoFailure.SAS_COMMITMENT_MISMATCH) {
                awaitingReveal.checkReveal(opening.responderNonce)
            }
        }
    }

    @Test
    fun `every nonce of 1000 exchanges is different`() {
        val nonces = mutableSetOf<String>()

        repeat(1_000) {
            val responder = resultWith(NoiseRole.RESPONDER).startSasExchange() as SasResponder
            val initiator = resultWith(NoiseRole.INITIATOR).startSasExchange() as SasInitiator
            val awaitingReveal = initiator.acceptCommitment(responder.commitment)
            nonces.add(awaitingReveal.initiatorNonce.hex())
            nonces.add(responder.reveal(awaitingReveal.initiatorNonce).responderNonce.hex())
        }

        assertEquals(2_000, nonces.size)
    }
}
