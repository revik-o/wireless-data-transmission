package com.revik.wdt.spike.s1.noise

import org.bouncycastle.crypto.InvalidCipherTextException
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import org.bouncycastle.crypto.params.AEADParameters
import org.bouncycastle.crypto.params.KeyParameter

class ChaChaPolyCipher {
    private val aead = ChaCha20Poly1305()

    fun encrypt(key: ByteArray, nonceCounter: Long, associatedData: ByteArray, plaintext: ByteArray): ByteArray {
        aead.init(true, parameters(key, nonceCounter, associatedData))
        val output = ByteArray(aead.getOutputSize(plaintext.size))
        val processedLength = aead.processBytes(plaintext, 0, plaintext.size, output, 0)
        aead.doFinal(output, processedLength)
        return output
    }

    fun decrypt(key: ByteArray, nonceCounter: Long, associatedData: ByteArray, ciphertext: ByteArray): ByteArray {
        if (ciphertext.size < NoiseConstants.TAG_LENGTH_BYTES) {
            throw NoiseException("ciphertext is shorter than the authentication tag")
        }
        aead.init(false, parameters(key, nonceCounter, associatedData))
        val output = ByteArray(aead.getOutputSize(ciphertext.size))
        try {
            val processedLength = aead.processBytes(ciphertext, 0, ciphertext.size, output, 0)
            aead.doFinal(output, processedLength)
        } catch (failure: InvalidCipherTextException) {
            throw NoiseException("authentication failed", failure)
        }
        return output
    }

    private fun parameters(key: ByteArray, nonceCounter: Long, associatedData: ByteArray): AEADParameters {
        val nonce = ByteArray(NoiseConstants.NONCE_LENGTH_BYTES)
        for (byteIndex in 0 until Long.SIZE_BYTES) {
            nonce[NoiseConstants.NONCE_COUNTER_OFFSET_BYTES + byteIndex] =
                (nonceCounter ushr (Byte.SIZE_BITS * byteIndex)).toByte()
        }
        return AEADParameters(KeyParameter(key), NoiseConstants.TAG_LENGTH_BYTES * Byte.SIZE_BITS, nonce, associatedData)
    }
}
