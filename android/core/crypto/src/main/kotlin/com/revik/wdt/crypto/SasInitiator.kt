package com.revik.wdt.crypto

import java.security.SecureRandom

class SasInitiator internal constructor(
    handshakeHash: ByteArray,
    private val randomSource: SecureRandom,
) : SasExchange {
    private val hashSecret = SingleUseSecret(sasValueCopy(handshakeHash))

    fun acceptCommitment(commitment: ByteArray): SasAwaitingReveal =
        hashSecret.spending(discard = SasAwaitingReveal::close) { hashBytes ->
            SasAwaitingReveal
                .builder()
                .handshakeHash(hashBytes)
                .commitment(commitment)
                .drawnNonce(randomSource.drawSasNonce())
                .build()
        }

    override fun close() = hashSecret.close()
}
