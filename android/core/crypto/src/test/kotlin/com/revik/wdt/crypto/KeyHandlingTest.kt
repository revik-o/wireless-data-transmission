package com.revik.wdt.crypto

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class KeyHandlingTest {
    @Test
    fun `a stored key pair shows only its fingerprint in both forms`() {
        val stored = ByteArray(KEY_LENGTH_BYTES) { 0x11 }
        val keyPair = StaticKeyPair.fromPrivateKey(stored)
        val text = keyPair.fingerprint.text
        val shortForm = keyPair.fingerprint.shortDisplayForm

        assertEquals(PublicKeyFingerprint.of(keyPair.publicKey), keyPair.fingerprint)
        assertEquals("StaticKeyPair($text)", keyPair.toString())
        assertEquals(text.take(16).uppercase(), shortForm.replace(":", ""))
        assertTrue(Regex("([0-9A-F]{2}:){7}[0-9A-F]{2}").matches(shortForm))
    }

    @Test
    fun `closing a key pair wipes its own copy and refuses further use`() {
        val stored = ByteArray(KEY_LENGTH_BYTES) { 0x11 }
        val keyPair = StaticKeyPair.fromPrivateKey(stored)
        val privateKey = keyPair.keyPair.privateKeyReference()
        assertFalse(privateKey.isWiped())

        keyPair.close()

        assertTrue(privateKey.isWiped())
        assertFalse(stored.isWiped())
        assertCryptoFailure(CryptoFailure.KEY_PAIR_CLOSED) { keyPair.keyPair.privateKeyReference() }
    }

    @Test
    fun `a handshake with a closed static key pair fails with a typed failure`() {
        listOf(NoiseRole.INITIATOR, NoiseRole.RESPONDER).forEach { role ->
            val exchange = Exchange()
            val side = if (role == NoiseRole.INITIATOR) exchange.initiator else exchange.responder
            side.staticKeyPair.close()

            assertCryptoFailure(CryptoFailure.KEY_PAIR_CLOSED) { exchange.run() }

            assertNull(side.exchange.nextMessage)
            assertTrue(side.secrets.all { secret -> secret.isWiped() })
        }
    }

    @Test
    fun `refuses an all zero private key`() {
        val zero = ByteArray(KEY_LENGTH_BYTES)

        assertCryptoFailure(CryptoFailure.ZERO_PRIVATE_KEY) { StaticKeyPair.fromPrivateKey(zero) }
        assertCryptoFailure(CryptoFailure.ZERO_PRIVATE_KEY) { X25519KeyPair.fromPrivateKey(zero) }
        assertCryptoFailure(CryptoFailure.ZERO_PRIVATE_KEY) { X25519KeyPair.generate(FixedRandom(zero)) }
        X25519KeyPair.fromPrivateKey(zero.copyOf().also { key -> key[KEY_LENGTH_BYTES - 1] = 1 })
    }

    @Test
    fun `a generator that throws is a typed failure and leaves no key bytes`() {
        val randomSource = FixedRandom(ByteArray(KEY_LENGTH_BYTES) { 0x33 })
        randomSource.duringDraw = { error("generator failure") }

        assertCryptoFailure(CryptoFailure.RANDOM_GENERATOR_FAILED) { X25519KeyPair.generate(randomSource) }

        assertTrue(randomSource.drawn.single().isWiped())
    }

    @Test
    fun `derived keys are wiped when the step that takes them throws`() {
        val handedOut = DerivedKeys(byteArrayOf(1), byteArrayOf(2))
        val mixed = DerivedKeys(ByteArray(KEY_LENGTH_BYTES) { 3 }, ByteArray(KEY_LENGTH_BYTES) { 4 })
        val symmetricState =
            NoiseSymmetricState(byteArrayOf(1)) { chainingKey, inputKeyMaterial ->
                mixed.also { check(chainingKey !== inputKeyMaterial) }
            }
        symmetricState.cipherState.close()

        assertFailsWith<IllegalStateException> { handedOut.wipedOnFailure { error("failure") } }
        assertCryptoFailure(CryptoFailure.CLOSED) { symmetricState.mixKey(byteArrayOf(1)) }

        assertTrue(listOf(handedOut.first, handedOut.second).all { key -> key.isWiped() })
        assertTrue(listOf(mixed.first, mixed.second).all { key -> key.isWiped() })
    }

    @Test
    fun `generated key pairs differ`() {
        assertFalse(StaticKeyPair.generate().publicKey.contentEquals(StaticKeyPair.generate().publicKey))
    }

    @Test
    fun `rejects an all zero result even when the primitive does not`() {
        val silentPrimitive =
            X25519Primitive { privateKey, publicKey -> ByteArray(minOf(privateKey.size, publicKey.size)) }

        assertCryptoFailure(CryptoFailure.LOW_ORDER_KEY) {
            CheckedX25519(silentPrimitive).sharedSecret(X25519KeyPair.generate(), X25519KeyPair.generate().publicKey)
        }
    }

    @Test
    fun `rejects a non canonical key before the primitive runs`() {
        var primitiveCallCount = 0
        val countingPrimitive =
            X25519Primitive { privateKey, publicKey ->
                primitiveCallCount++
                ByteArray(minOf(privateKey.size, publicKey.size))
            }
        val highBitKey = ByteArray(KEY_LENGTH_BYTES).also { key -> key[KEY_LENGTH_BYTES - 1] = 0x80.toByte() }

        assertFailsWith<CryptoException> {
            CheckedX25519(countingPrimitive).sharedSecret(X25519KeyPair.generate(), highBitKey)
        }

        assertEquals(0, primitiveCallCount)
    }

    @Test
    fun `the handshake result hands out copies`() {
        val exchange = Exchange().run()
        val result = exchange.initiator.handshake.split()

        result.handshakeHash.fill(0)
        result.remoteStaticPublicKey.fill(0)

        assertFalse(result.handshakeHash.isWiped())
        assertContentEquals(exchange.responder.staticKeyPair.publicKey, result.remoteStaticPublicKey)
    }
}
