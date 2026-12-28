package com.revik.wdt.crypto

import org.bouncycastle.crypto.digests.SHA256Digest

private const val COMMITMENT_LABEL = "WDT SAS commitment v1"

internal object SasCommitmentDigest {
    fun of(
        handshakeHash: ByteArray,
        responderNonce: ByteArray,
    ): ByteArray {
        val digest = SHA256Digest()
        listOf(COMMITMENT_LABEL.encodeToByteArray(), handshakeHash, responderNonce)
            .forEach { input -> digest.update(input, 0, input.size) }
        val commitment = ByteArray(digest.digestSize)
        digest.doFinal(commitment, 0)
        return commitment
    }
}
