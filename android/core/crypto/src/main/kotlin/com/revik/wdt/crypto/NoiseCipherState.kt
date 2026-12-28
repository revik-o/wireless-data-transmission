package com.revik.wdt.crypto

import org.bouncycastle.crypto.InvalidCipherTextException
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import org.bouncycastle.crypto.params.AEADParameters
import org.bouncycastle.crypto.params.KeyParameter
import java.io.Closeable

private const val NONCE_LENGTH_BYTES = 12
private const val NONCE_COUNTER_OFFSET = 4
private const val TAG_LENGTH_BITS = 128

internal class NoiseCipherState : Closeable {
    private enum class Phase {
        UNKEYED,
        KEYED,
        CLOSED,
    }

    val key = ByteArray(KEY_LENGTH_BYTES)
    private var phase = Phase.UNKEYED
    private var counter = 0L

    val hasKey: Boolean
        get() {
            requireOpen()
            return phase == Phase.KEYED
        }

    fun initializeKey(newKey: ByteArray) {
        requireOpen()
        newKey.copyInto(key)
        counter = 0L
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
        val keyParameter = KeyParameter(key)
        try {
            val cipher = ChaCha20Poly1305()
            cipher.init(isEncrypting, AEADParameters(keyParameter, TAG_LENGTH_BITS, nonce(), associatedData))
            val output = ByteArray(cipher.getOutputSize(input.size))
            val processedLength = cipher.processBytes(input, 0, input.size, output, 0)
            cipher.doFinal(output, processedLength)
            counter++
            return output
        } catch (expectedTamperedInput: InvalidCipherTextException) {
            throw CryptoException(CryptoFailure.HANDSHAKE_DECRYPTION_FAILED)
        } finally {
            keyParameter.key.fill(0)
        }
    }

    private fun nonce(): ByteArray =
        ByteArray(NONCE_LENGTH_BYTES) { index ->
            if (index < NONCE_COUNTER_OFFSET) {
                0
            } else {
                (counter ushr ((index - NONCE_COUNTER_OFFSET) * Byte.SIZE_BITS)).toByte()
            }
        }
}
