package com.revik.wdt.crypto

import java.security.SecureRandom

class SasResponder internal constructor(
    handshakeHash: ByteArray,
    randomSource: SecureRandom,
) : SasExchange {
    private val hashBytes = sasValueCopy(handshakeHash)
    private val responderNonce = SingleUseSecret(randomSource.drawSasNonce())
    private val commitmentBytes = responderNonce.reading { nonce -> SasCommitmentDigest.of(hashBytes, nonce) }

    val commitment: ByteArray get() = commitmentBytes.copyOf()

    fun reveal(initiatorNonce: ByteArray): SasOpening =
        responderNonce.spending { nonce ->
            val code =
                sasValueCopy(initiatorNonce).wipedAfter { peerNonce -> SasCode.derive(hashBytes, nonce, peerNonce) }
            SasOpening(nonce.copyOf(), code)
        }

    override fun close() = responderNonce.close()
}
