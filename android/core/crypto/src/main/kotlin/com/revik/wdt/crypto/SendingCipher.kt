package com.revik.wdt.crypto

import com.revik.wdt.protocol.ProtocolLimits
import org.bouncycastle.crypto.modes.AEADCipher
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import java.io.Closeable

private const val LENGTH_PREFIX_BYTES = 2

class SendingCipher internal constructor(
    private val state: TransportCipherState,
    private val cipherFactory: () -> AEADCipher,
) : Closeable {
    internal constructor(state: TransportCipherState) : this(state, { ChaCha20Poly1305() })

    fun encryptFrame(plaintext: ByteArray): ByteArray {
        if (plaintext.size !in 1..ProtocolLimits.MAXIMUM_RECORD_PLAINTEXT_BYTES) {
            throw CryptoException(CryptoFailure.PLAINTEXT_LENGTH)
        }
        return state.processingRecord(CryptoFailure.TRANSPORT_CIPHER_DISABLED) { key, counter ->
            cipherFactory().processingWith(true, key, counter, ByteArray(0)) { cipher ->
                val ciphertextLength = cipher.getOutputSize(plaintext.size)
                val frame = ByteArray(LENGTH_PREFIX_BYTES + ciphertextLength)
                frame[0] = (ciphertextLength ushr Byte.SIZE_BITS).toByte()
                frame[1] = ciphertextLength.toByte()
                val processedLength = cipher.processBytes(plaintext, 0, plaintext.size, frame, LENGTH_PREFIX_BYTES)
                cipher.doFinal(frame, LENGTH_PREFIX_BYTES + processedLength)
                frame
            }
        }
    }

    override fun close() = state.close()
}
