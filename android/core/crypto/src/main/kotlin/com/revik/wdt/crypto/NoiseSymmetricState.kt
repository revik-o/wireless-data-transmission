package com.revik.wdt.crypto

import org.bouncycastle.crypto.digests.SHA256Digest
import java.io.Closeable

private const val PROTOCOL_NAME = "Noise_XX_25519_ChaChaPoly_SHA256"

internal class NoiseSymmetricState(
    prologue: ByteArray,
    private val deriveKeys: (ByteArray, ByteArray) -> DerivedKeys,
) : Closeable {
    constructor(prologue: ByteArray) : this(prologue, NoiseKeyDerivation::derive)

    val chainingKey = PROTOCOL_NAME.encodeToByteArray()
    val handshakeHash = PROTOCOL_NAME.encodeToByteArray()
    val cipherState = NoiseCipherState()
    private var isClosed = false

    init {
        mixHash(prologue)
    }

    fun mixHash(data: ByteArray) {
        requireOpen()
        val digest = SHA256Digest()
        digest.update(handshakeHash, 0, handshakeHash.size)
        digest.update(data, 0, data.size)
        digest.doFinal(handshakeHash, 0)
    }

    fun mixKey(inputKeyMaterial: ByteArray) {
        requireOpen()
        val derivedKeys = deriveKeys(chainingKey, inputKeyMaterial)
        try {
            derivedKeys.first.copyInto(chainingKey)
            cipherState.initializeKey(derivedKeys.second)
        } finally {
            derivedKeys.wipe()
        }
    }

    fun encryptAndHash(plaintext: ByteArray): ByteArray {
        val ciphertext =
            if (cipherState.hasKey) cipherState.encrypt(handshakeHash, plaintext) else plaintext.copyOf()
        mixHash(ciphertext)
        return ciphertext
    }

    fun decryptAndHash(ciphertext: ByteArray): ByteArray {
        val plaintext =
            if (cipherState.hasKey) cipherState.decrypt(handshakeHash, ciphertext) else ciphertext.copyOf()
        mixHash(ciphertext)
        return plaintext
    }

    fun split(): DerivedKeys {
        requireOpen()
        return deriveKeys(chainingKey, ByteArray(0))
    }

    override fun close() {
        isClosed = true
        chainingKey.fill(0)
        handshakeHash.fill(0)
        cipherState.close()
    }

    private fun requireOpen() {
        if (isClosed) throw CryptoException(CryptoFailure.CLOSED)
    }
}
