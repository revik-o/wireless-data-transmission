package com.revik.wdt.crypto

import java.security.ProviderException
import java.security.SecureRandom
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

class SasExchangeTest {
    @Test
    fun `two handshakes of the same devices give different codes`() {
        val codes =
            listOf(0x33, 0x44).map { ephemeralByte ->
                val sides =
                    NoiseRole.entries.map { role ->
                        Side(
                            role = role,
                            staticPrivateKey = nonceOf(role.ordinal + 1),
                            ephemeralPrivateKey = nonceOf(ephemeralByte),
                        )
                    }
                val handshakes = Exchange(sides.first(), sides.last()).run()
                val responderResult = handshakes.responder.handshake.split()
                val responder = responderResult.startSasExchangeWith(FixedRandom(nonceOf(5))) as SasResponder
                responder.reveal(nonceOf(6)).code.digits
            }

        assertNotEquals(codes.first(), codes.last())
    }

    @Test
    fun `a handshake result starts one exchange for its own role and none after close`() {
        NoiseRole.entries.forEach { role ->
            val result = resultWith(role)
            val closedResult = resultWith(role)
            closedResult.close()

            val exchange = result.startSasExchange()

            assertEquals(role == NoiseRole.INITIATOR, exchange is SasInitiator)
            assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { result.startSasExchange() }
            assertCryptoFailure(CryptoFailure.CLOSED) { closedResult.startSasExchange() }
        }
    }

    @Test
    fun `every step works once`() {
        val responder = SasResponder(sessionHash, FixedRandom(nonceOf(1)))
        val initiator = SasInitiator(sessionHash, FixedRandom(nonceOf(2)))
        val awaitingReveal = initiator.acceptCommitment(responder.commitment)
        val opening = responder.reveal(nonceOf(2))
        awaitingReveal.checkReveal(opening.responderNonce)
        val secondUses =
            listOf<() -> Any>(
                { responder.reveal(nonceOf(2)) },
                { initiator.acceptCommitment(responder.commitment) },
                { awaitingReveal.checkReveal(opening.responderNonce) },
                { awaitingReveal.initiatorNonce },
            )

        secondUses.forEach { use -> assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED, use) }
    }

    @Test
    fun `no step works after close`() {
        val responder = SasResponder(sessionHash, FixedRandom(nonceOf(1)))
        val initiator = SasInitiator(sessionHash, FixedRandom(nonceOf(2)))
        val awaitingReveal =
            SasInitiator(sessionHash, FixedRandom(nonceOf(2))).acceptCommitment(responder.commitment)
        listOf(responder, initiator, awaitingReveal).forEach { step -> step.close() }
        val uses =
            listOf<() -> Any>(
                { responder.reveal(nonceOf(2)) },
                { initiator.acceptCommitment(responder.commitment) },
                { awaitingReveal.checkReveal(nonceOf(1)) },
                { awaitingReveal.initiatorNonce },
            )

        uses.forEach { use -> assertCryptoFailure(CryptoFailure.CLOSED, use) }
    }

    @Test
    fun `refuses every value that does not have 32 bytes and gives nothing afterwards`() {
        listOf(0, 31, 33).forEach { length ->
            val wrong = ByteArray(length)
            val responder = SasResponder(sessionHash, FixedRandom(nonceOf(1)))
            val initiatorRandom = FixedRandom(nonceOf(2))
            val initiator = SasInitiator(sessionHash, initiatorRandom)
            val awaitingReveal =
                SasInitiator(sessionHash, FixedRandom(nonceOf(2))).acceptCommitment(responder.commitment)
            val refusals =
                listOf<() -> Any>(
                    { SasResponder(wrong, SecureRandom()) },
                    { SasInitiator(wrong, SecureRandom()) },
                    { responder.reveal(wrong) },
                    { initiator.acceptCommitment(wrong) },
                    { awaitingReveal.checkReveal(wrong) },
                )

            refusals.forEach { refusal -> assertCryptoFailure(CryptoFailure.SAS_VALUE_LENGTH, refusal) }
            assertEquals(0, initiatorRandom.drawn.size)
            assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { responder.reveal(nonceOf(2)) }
            assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { initiator.acceptCommitment(nonceOf(3)) }
            assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { awaitingReveal.checkReveal(nonceOf(1)) }
        }
    }

    @Test
    fun `copies every array in and out`() {
        val handshakeHash = sessionHash.copyOf()
        val responder = SasResponder(handshakeHash, FixedRandom(nonceOf(1)))
        val initiator = SasInitiator(handshakeHash, FixedRandom(nonceOf(2)))
        handshakeHash.fill(0)
        val commitment = responder.commitment
        val awaitingReveal = initiator.acceptCommitment(commitment)
        commitment.fill(0)
        awaitingReveal.initiatorNonce.fill(0)
        val opening = responder.reveal(awaitingReveal.initiatorNonce)
        opening.responderNonce.fill(0)

        val code = awaitingReveal.checkReveal(opening.responderNonce)

        assertContentEquals(expectedCommitment(sessionHash, nonceOf(1)), responder.commitment)
        assertEquals(expectedCode(sessionHash, nonceOf(1), nonceOf(2)), code.digits)
    }

    @Test
    fun `wipes its nonce after the last step, after a failure and on close`() {
        val endings =
            listOf<(SasResponder, SasAwaitingReveal) -> Unit>(
                { responder, awaitingReveal ->
                    responder.reveal(nonceOf(2))
                    awaitingReveal.checkReveal(nonceOf(1))
                },
                { responder, awaitingReveal ->
                    assertCryptoFailure(CryptoFailure.SAS_VALUE_LENGTH) { responder.reveal(ByteArray(1)) }
                    assertCryptoFailure(CryptoFailure.SAS_COMMITMENT_MISMATCH) {
                        awaitingReveal.checkReveal(nonceOf(9))
                    }
                },
                { responder, awaitingReveal ->
                    responder.close()
                    awaitingReveal.close()
                },
            )

        endings.forEach { ending ->
            val responderRandom = FixedRandom(nonceOf(1))
            val initiatorRandom = FixedRandom(nonceOf(2))
            val responder = SasResponder(sessionHash, responderRandom)
            val awaitingReveal = SasInitiator(sessionHash, initiatorRandom).acceptCommitment(responder.commitment)
            val nonces = responderRandom.drawn + initiatorRandom.drawn
            assertEquals(2, nonces.count { nonce -> !nonce.isWiped() })

            ending(responder, awaitingReveal)

            assertTrue(nonces.all { nonce -> nonce.isWiped() })
        }
    }

    @Test
    fun `a close while the nonce is drawn gives nothing and wipes the nonce`() {
        NoiseRole.entries.forEach { role ->
            val randomSource = FixedRandom(nonceOf(1))
            val result = resultWith(role)
            var outcome: Any? = null

            assertCryptoFailure(CryptoFailure.CLOSED) {
                if (role == NoiseRole.RESPONDER) {
                    randomSource.duringDraw = { result.close() }
                    outcome = result.startSasExchangeWith(randomSource)
                } else {
                    val initiator = result.startSasExchangeWith(randomSource) as SasInitiator
                    randomSource.duringDraw = { initiator.close() }
                    outcome = initiator.acceptCommitment(nonceOf(3))
                }
            }

            assertNull(outcome)
            assertTrue(randomSource.drawn.single().isWiped())
        }
    }

    @Test
    fun `a generator that throws is a typed failure on both sides and gives nothing`() {
        val responderResult = resultWith(NoiseRole.RESPONDER)
        val randomSource = FixedRandom(nonceOf(1))
        randomSource.duringDraw = { throw ProviderException() }
        val initiator = resultWith(NoiseRole.INITIATOR).startSasExchangeWith(randomSource) as SasInitiator

        val failures =
            listOf(
                assertFailsWith<CryptoException> { responderResult.startSasExchangeWith(randomSource) },
                assertFailsWith<CryptoException> { initiator.acceptCommitment(nonceOf(3)) },
            )

        failures.forEach { failure ->
            assertEquals(CryptoFailure.RANDOM_GENERATOR_FAILED, failure.failure)
            assertNull(failure.cause)
        }

        assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { responderResult.startSasExchange() }
        assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { initiator.acceptCommitment(nonceOf(3)) }
        assertEquals(2, randomSource.drawn.count { nonce -> nonce.isWiped() })
    }

    @Test
    fun `wipes a local copy after its use and after a failure`() {
        val used = byteArrayOf(1)
        val failed = byteArrayOf(2)

        assertEquals(1, used.wipedAfter { bytes -> bytes.single().toInt() })
        assertFailsWith<IllegalStateException> { failed.wipedAfter { error("failed") } }

        assertTrue(used.isWiped() && failed.isWiped())
    }

    @Test
    fun `no text of a step, a code or a failure shows a value`() {
        val responder = SasResponder(sessionHash, FixedRandom(nonceOf(1)))
        val initiator = SasInitiator(sessionHash, FixedRandom(nonceOf(2)))
        val awaitingReveal = initiator.acceptCommitment(responder.commitment)
        val opening = responder.reveal(nonceOf(2))

        listOf(responder, initiator, awaitingReveal, opening, opening.code).forEach { shown ->
            assertEquals("${shown.javaClass.name}@${Integer.toHexString(shown.hashCode())}", shown.toString())
        }
        val failure = runCatching { awaitingReveal.checkReveal(nonceOf(9)) }.exceptionOrNull() as CryptoException
        assertEquals("SAS_COMMITMENT_MISMATCH", failure.message)
        assertFalse(failure.cause != null)
    }
}
