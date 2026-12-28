package com.revik.wdt.crypto

import java.io.Closeable

class SasAwaitingReveal private constructor(
    private val hashBytes: ByteArray,
    private val commitmentBytes: ByteArray,
    drawnNonce: ByteArray,
) : Closeable {
    private val nonceSecret = SingleUseSecret(drawnNonce)

    val initiatorNonce: ByteArray get() = nonceSecret.reading { nonce -> nonce.copyOf() }

    fun checkReveal(responderNonce: ByteArray): SasCode =
        nonceSecret.spending { nonce ->
            sasValueCopy(responderNonce).wipedAfter { revealedNonce ->
                val commitment = SasCommitmentDigest.of(hashBytes, revealedNonce)
                if (!commitment.contentEquals(commitmentBytes)) {
                    throw CryptoException(CryptoFailure.SAS_COMMITMENT_MISMATCH)
                }
                SasCode.derive(hashBytes, revealedNonce, nonce)
            }
        }

    override fun close() = nonceSecret.close()

    internal class Builder {
        private var handshakeHash: ByteArray? = null
        private var commitment: ByteArray? = null
        private var drawnNonce: ByteArray? = null

        fun handshakeHash(handshakeHash: ByteArray) = apply { this.handshakeHash = sasValueCopy(handshakeHash) }

        fun commitment(commitment: ByteArray) = apply { this.commitment = sasValueCopy(commitment) }

        fun drawnNonce(drawnNonce: ByteArray) = apply { this.drawnNonce = drawnNonce }

        fun build() =
            SasAwaitingReveal(
                hashBytes = requireNotNull(handshakeHash) { "handshakeHash is required" },
                commitmentBytes = requireNotNull(commitment) { "commitment is required" },
                drawnNonce = requireNotNull(drawnNonce) { "drawnNonce is required" },
            )
    }

    internal companion object {
        fun builder() = Builder()
    }
}
