package com.revik.wdt.spike.s1.noise

class CipherState {
    private val cipher = ChaChaPolyCipher()
    private var key: ByteArray? = null
    private var nonceCounter = 0L

    val hasKey: Boolean
        get() = key != null

    fun initializeKey(newKey: ByteArray?) {
        key = newKey
        nonceCounter = 0L
    }

    fun encryptWithAssociatedData(associatedData: ByteArray, plaintext: ByteArray): ByteArray {
        val currentKey = key ?: return plaintext
        val ciphertext = cipher.encrypt(currentKey, takeNonceCounter(), associatedData, plaintext)
        nonceCounter += 1
        return ciphertext
    }

    fun decryptWithAssociatedData(associatedData: ByteArray, ciphertext: ByteArray): ByteArray {
        val currentKey = key ?: return ciphertext
        val plaintext = cipher.decrypt(currentKey, takeNonceCounter(), associatedData, ciphertext)
        nonceCounter += 1
        return plaintext
    }

    private fun takeNonceCounter(): Long {
        if (nonceCounter == EXHAUSTED_NONCE_COUNTER) {
            throw NoiseException("nonce counter exhausted")
        }
        return nonceCounter
    }

    private companion object {
        const val EXHAUSTED_NONCE_COUNTER = -1L
    }
}
