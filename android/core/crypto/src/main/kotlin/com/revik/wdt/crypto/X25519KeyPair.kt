package com.revik.wdt.crypto

import org.bouncycastle.crypto.params.X25519PrivateKeyParameters
import java.io.Closeable
import java.security.SecureRandom

internal const val KEY_LENGTH_BYTES = 32

internal fun ByteArray.isAllZero(): Boolean = fold(0) { accumulatedBits, byte -> accumulatedBits or byte.toInt() } == 0

private fun publicKeyOf(privateKey: ByteArray): ByteArray =
    X25519PrivateKeyParameters(privateKey, 0).generatePublicKey().encoded

internal class X25519KeyPair private constructor(
    privateKeyBytes: ByteArray,
    derivePublicKey: (ByteArray) -> ByteArray,
) : Closeable {
    private val privateKey = SecretBytes(privateKeyBytes, CryptoFailure.KEY_PAIR_CLOSED)
    val publicKey: ByteArray =
        wipedOnFailure({ privateKeyBytes.fill(0) }) { derivePublicKey(privateKeyBytes) }

    fun usingPrivateKey(operation: (ByteArray) -> ByteArray): ByteArray = privateKey.reading(operation)

    fun copy(): X25519KeyPair {
        val knownPublicKey = publicKey.copyOf()
        return X25519KeyPair(usingPrivateKey { bytes -> bytes.copyOf() }) { privateKeyCopy -> knownPublicKey }
    }

    override fun close() = privateKey.close()

    companion object {
        fun generate(): X25519KeyPair = generate(createRandomSource = { SecureRandom() })

        fun generate(
            createRandomSource: () -> SecureRandom,
            derivePublicKey: (ByteArray) -> ByteArray = ::publicKeyOf,
        ): X25519KeyPair {
            val privateKey = ByteArray(KEY_LENGTH_BYTES)
            runCatching { createRandomSource().nextBytes(privateKey) }.onFailure {
                privateKey.fill(0)
                throw CryptoException(CryptoFailure.RANDOM_GENERATOR_FAILED)
            }
            requireNotAllZero(privateKey)
            return X25519KeyPair(privateKey, derivePublicKey)
        }

        fun fromPrivateKey(privateKey: ByteArray): X25519KeyPair {
            require(privateKey.size == KEY_LENGTH_BYTES) { "a private key has $KEY_LENGTH_BYTES bytes" }
            requireNotAllZero(privateKey)
            return X25519KeyPair(privateKey.copyOf(), ::publicKeyOf)
        }

        private fun requireNotAllZero(privateKey: ByteArray) {
            if (privateKey.isAllZero()) throw CryptoException(CryptoFailure.ZERO_PRIVATE_KEY)
        }
    }
}
