package com.revik.wdt.crypto

private const val HIGH_BIT_MASK = 0x80
private const val LOWEST_PRIME_BYTE = 0xed
private const val HIGHEST_PRIME_BYTE = 0x7f
private const val MAXIMUM_BYTE = 0xff

internal class CheckedX25519(
    private val primitive: X25519Primitive = X25519Primitive.lightweight,
) : DiffieHellman {
    override fun sharedSecret(
        keyPair: X25519KeyPair,
        remotePublicKey: ByteArray,
    ): ByteArray {
        if (!isCanonical(remotePublicKey)) throw CryptoException(CryptoFailure.NON_CANONICAL_KEY)
        val sharedSecret = keyPair.usingPrivateKey { privateKey -> agree(privateKey, remotePublicKey) }
        if (isAllZero(sharedSecret)) throw CryptoException(CryptoFailure.LOW_ORDER_KEY)
        return sharedSecret
    }

    private fun agree(
        privateKey: ByteArray,
        remotePublicKey: ByteArray,
    ): ByteArray =
        try {
            primitive.agree(privateKey, remotePublicKey)
        } catch (expectedAllZeroResult: IllegalStateException) {
            throw CryptoException(CryptoFailure.LOW_ORDER_KEY)
        }

    private fun isCanonical(publicKey: ByteArray): Boolean {
        if (publicKey.size != KEY_LENGTH_BYTES) return false
        val bytes = publicKey.map { byte -> byte.toInt() and MAXIMUM_BYTE }
        val isAtLeastPrime =
            bytes.last() == HIGHEST_PRIME_BYTE &&
                bytes.subList(1, bytes.lastIndex).all { byte -> byte == MAXIMUM_BYTE } &&
                bytes.first() >= LOWEST_PRIME_BYTE
        return bytes.last() and HIGH_BIT_MASK == 0 && !isAtLeastPrime
    }

    private fun isAllZero(sharedSecret: ByteArray): Boolean =
        sharedSecret.fold(0) { accumulatedBits, byte -> accumulatedBits or byte.toInt() } == 0
}
