package com.revik.wdt.crypto

import org.bouncycastle.crypto.agreement.X25519Agreement
import org.bouncycastle.crypto.generators.X25519KeyPairGenerator
import org.bouncycastle.crypto.params.X25519KeyGenerationParameters
import org.bouncycastle.crypto.params.X25519PrivateKeyParameters
import org.bouncycastle.crypto.params.X25519PublicKeyParameters
import java.security.SecureRandom
import kotlin.test.Test
import kotlin.test.assertContentEquals

class LightweightPrimitivesTest {
    @Test
    fun `two lightweight x25519 key pairs derive the same shared secret`() {
        val keyPairGenerator = X25519KeyPairGenerator()
        keyPairGenerator.init(X25519KeyGenerationParameters(SecureRandom()))
        val initiatorKeyPair = keyPairGenerator.generateKeyPair()
        val responderKeyPair = keyPairGenerator.generateKeyPair()

        val initiatorSecret =
            deriveSharedSecret(
                privateKey = initiatorKeyPair.private as X25519PrivateKeyParameters,
                publicKey = responderKeyPair.public as X25519PublicKeyParameters,
            )
        val responderSecret =
            deriveSharedSecret(
                privateKey = responderKeyPair.private as X25519PrivateKeyParameters,
                publicKey = initiatorKeyPair.public as X25519PublicKeyParameters,
            )

        assertContentEquals(initiatorSecret, responderSecret)
    }

    private fun deriveSharedSecret(
        privateKey: X25519PrivateKeyParameters,
        publicKey: X25519PublicKeyParameters,
    ): ByteArray {
        val agreement = X25519Agreement()
        agreement.init(privateKey)
        val sharedSecret = ByteArray(agreement.agreementSize)
        agreement.calculateAgreement(publicKey, sharedSecret, 0)
        return sharedSecret
    }
}
