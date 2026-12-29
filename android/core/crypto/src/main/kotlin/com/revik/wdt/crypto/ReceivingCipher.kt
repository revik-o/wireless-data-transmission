package com.revik.wdt.crypto

import com.revik.wdt.protocol.ProtocolLimits
import org.bouncycastle.crypto.modes.AEADCipher
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import java.io.Closeable

private const val PIECE_LENGTH_BYTES = 8_192

private val frameLengths =
    ProtocolLimits.MINIMUM_TRANSPORT_FRAME_BYTES..ProtocolLimits.MAXIMUM_TRANSPORT_FRAME_BYTES

class ReceivingCipher internal constructor(
    private val state: TransportCipherState,
    private val cipherFactory: () -> AEADCipher,
) : Closeable {
    private val piece = ByteArray(PIECE_LENGTH_BYTES)

    internal constructor(state: TransportCipherState) : this(state, { ChaCha20Poly1305() })

    fun decryptInPlace(
        frame: ByteArray,
        offset: Int,
        length: Int,
    ): Int {
        require(offset >= 0 && length >= 0 && length <= frame.size - offset) { "the frame lies outside the array" }
        var hasSucceeded = false
        try {
            val plaintextLength =
                state.processingRecord(CryptoFailure.TRANSPORT_DECRYPTION_FAILED) { key, counter ->
                    if (length !in frameLengths) throw CryptoException(CryptoFailure.TRANSPORT_DECRYPTION_FAILED)
                    cipherFactory().processingWith(false, key, counter, ByteArray(0)) { cipher ->
                        decryptPieces(cipher, frame, offset, length)
                    }
                }
            hasSucceeded = true
            return plaintextLength
        } finally {
            if (!hasSucceeded) frame.fill(0, offset, offset + length)
        }
    }

    override fun close() = state.close()

    private fun decryptPieces(
        cipher: AEADCipher,
        frame: ByteArray,
        offset: Int,
        length: Int,
    ): Int {
        var consumedLength = 0
        var plaintextLength = 0
        while (consumedLength < length) {
            val pieceLength = minOf(piece.size, length - consumedLength)
            frame.copyInto(piece, 0, offset + consumedLength, offset + consumedLength + pieceLength)
            plaintextLength += cipher.processBytes(piece, 0, pieceLength, frame, offset + plaintextLength)
            consumedLength += pieceLength
        }
        return plaintextLength + cipher.doFinal(frame, offset + plaintextLength)
    }
}
