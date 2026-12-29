package com.revik.wdt.crypto

import org.junit.Rule
import org.junit.rules.Timeout
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class ClosingTest {
    @get:Rule
    val timeout: Timeout = Timeout.seconds(120)

    @Test
    fun `a close during any diffie hellman operation returns no data and leaves every array wiped`() {
        NoiseRole.entries.forEach { role ->
            (1..3).forEach { closingOperation ->
                val exchange = Exchange()
                val side = if (role == NoiseRole.INITIATOR) exchange.initiator else exchange.responder
                side.diffieHellman.afterAgreement = {
                    if (side.diffieHellman.operationCount == closingOperation) {
                        assertFalse(
                            side.diffieHellman.sharedSecrets
                                .last()
                                .isWiped(),
                        )
                        assertFalse(side.secrets.first().isWiped())
                        side.handshake.close()
                    }
                }

                assertCryptoFailure(CryptoFailure.CLOSED) { exchange.run() }

                assertEquals(closingOperation, side.diffieHellman.operationCount)
                assertUnusable(side)
            }
        }
    }

    @Test
    fun `a close from another thread waits for the running step and then wipes`() {
        val side = Exchange().run(messageCount = 2).initiator
        val closer = Thread { side.handshake.close() }
        side.diffieHellman.afterAgreement = {
            closer.start()
            assertTrue(closer.isBlockedSoon())
            assertFalse(side.secrets.first().isWiped())
        }

        side.perform(HandshakeMessage.THIRD, controlPayload)
        closer.join()

        assertFalse(closer.isAlive)
        assertUnusable(side)
    }

    @Test
    fun `a close during the second message waits and the fingerprint still comes out`() {
        val exchange = Exchange().run(messageCount = 1)
        val secondMessage = exchange.responder.perform(HandshakeMessage.SECOND)
        val side = exchange.initiator
        val initiator = side.handshake as InitiatorHandshake
        val closer = Thread { initiator.close() }
        side.diffieHellman.afterAgreement = {
            if (closer.state == Thread.State.NEW) {
                closer.start()
                assertTrue(closer.isBlockedSoon())
            }
        }

        val fingerprint = initiator.readSecondMessage(secondMessage)
        closer.join()

        assertEquals(exchange.responder.staticKeyPair.fingerprint, fingerprint)
        assertUnusable(side)
    }

    @Test
    fun `every entry point waits for the lock of the handshake`() {
        val calls =
            listOf<(Side) -> Any?>(
                { side -> side.handshake.close() },
                { side -> runCatching { side.handshake.split() }.getOrNull() },
                { side -> side.handshake.remoteStaticPublicKey() },
                { side -> side.exchange.nextMessage },
            )

        calls.forEach { call ->
            val side = Exchange().run().initiator
            var outcome: Any? = null
            val caller = Thread { outcome = call(side) }
            synchronized(side.exchange) {
                caller.start()
                assertTrue(caller.isBlockedSoon())
                side.handshake.close()
            }
            caller.join()
            assertFalse(caller.isAlive)
            assertTrue(outcome == null || outcome == Unit)
        }
    }

    @Test
    fun `a closed symmetric or cipher state refuses every operation`() {
        val symmetricState = NoiseSymmetricState(byteArrayOf(1))
        val cipherState = NoiseCipherState()
        symmetricState.close()
        cipherState.close()
        val operations =
            listOf<() -> Any>(
                { symmetricState.mixHash(byteArrayOf(1)) },
                { symmetricState.mixKey(byteArrayOf(1)) },
                { symmetricState.encryptAndHash(byteArrayOf(1)) },
                { symmetricState.decryptAndHash(byteArrayOf(1)) },
                { symmetricState.split() },
                { cipherState.hasKey },
                { cipherState.initializeKey(ByteArray(KEY_LENGTH_BYTES)) },
                { cipherState.encrypt(emptyPayload, byteArrayOf(1)) },
                { cipherState.decrypt(emptyPayload, byteArrayOf(1)) },
            )

        operations.forEach { operation -> assertCryptoFailure(CryptoFailure.CLOSED, operation) }
        assertTrue(symmetricState.chainingKey.isWiped())
        assertTrue(symmetricState.handshakeHash.isWiped())
    }

    @Test
    fun `a secret closed during its use returns nothing`() {
        val secret = SecretBytes(byteArrayOf(1), CryptoFailure.CLOSED)
        val outcome = byteArrayOf(7)

        assertCryptoFailure(CryptoFailure.CLOSED) {
            secret.reading { bytes ->
                secret.close()
                assertTrue(bytes.isWiped())
                outcome
            }
        }
        assertTrue(outcome.isWiped())
        assertCryptoFailure(CryptoFailure.CLOSED) { secret.reading { error("a closed secret is not read") } }
    }

    @Test
    fun `a close from another thread waits for the running use of a secret`() {
        val secret = SecretBytes(byteArrayOf(1), CryptoFailure.CLOSED)
        val closer = Thread { secret.close() }

        val outcome =
            secret.reading { bytes ->
                closer.start()
                assertTrue(closer.isBlockedSoon())
                bytes.copyOf()
            }
        closer.join()

        assertContentEquals(byteArrayOf(1), outcome)
        assertFalse(closer.isAlive)
    }
}
