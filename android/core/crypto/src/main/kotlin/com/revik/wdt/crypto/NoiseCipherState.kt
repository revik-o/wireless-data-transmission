package com.revik.wdt.crypto

import org.bouncycastle.crypto.InvalidCipherTextException
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import java.io.Closeable

internal class NoiseCipherState : Closeable {
    private enum class Phase {
        UNKEYED,
        KEYED,
        CLOSED,
    }

    val key = ByteArray(KEY_LENGTH_BYTES)
    private var phase = Phase.UNKEYED
    private var counter = 0uL

    val hasKey: Boolean
        get() {
            requireOpen()
            return phase == Phase.KEYED
        }

    fun initializeKey(newKey: ByteArray) {
        requireOpen()
        newKey.copyInto(key)
        counter = 0uL
        phase = Phase.KEYED
    }

    fun encrypt(
        associatedData: ByteArray,
        plaintext: ByteArray,
    ): ByteArray = process(true, associatedData, plaintext)

    fun decrypt(
        associatedData: ByteArray,
        ciphertext: ByteArray,
    ): ByteArray = process(false, associatedData, ciphertext)

    override fun close() {
        key.fill(0)
        phase = Phase.CLOSED
    }

    private fun requireOpen() {
        if (phase == Phase.CLOSED) throw CryptoException(CryptoFailure.CLOSED)
    }

    private fun process(
        isEncrypting: Boolean,
        associatedData: ByteArray,
        input: ByteArray,
    ): ByteArray {
        check(hasKey) { "the cipher has no key" }
        try {
            val output =
                ChaCha20Poly1305().processingWith(isEncrypting, key, counter, associatedData) { cipher ->
                    val processed = ByteArray(cipher.getOutputSize(input.size))
                    val processedLength = cipher.processBytes(input, 0, input.size, processed, 0)
                    cipher.doFinal(processed, processedLength)
                    processed
                }
            counter++
            return output
        } catch (expectedTamperedInput: InvalidCipherTextException) {
            throw CryptoException(CryptoFailure.HANDSHAKE_DECRYPTION_FAILED)
        }
    }
}
