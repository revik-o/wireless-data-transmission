package com.revik.wdt.spike.s3.noise

class NoiseTransport(
    private val sendingCipherState: CipherState,
    private val receivingCipherState: CipherState,
    val handshakeHash: ByteArray,
) {
    private var hasFailed = false

    fun encrypt(plaintext: ByteArray): ByteArray = endSessionOnFailure { sendingCipherState.encryptWithAssociatedData(NO_ASSOCIATED_DATA, plaintext) }

    fun decrypt(ciphertext: ByteArray): ByteArray = endSessionOnFailure { receivingCipherState.decryptWithAssociatedData(NO_ASSOCIATED_DATA, ciphertext) }

    private fun <Result> endSessionOnFailure(operation: () -> Result): Result {
        check(!hasFailed) { "the transport failed and the session is over" }
        try {
            return operation()
        } catch (failure: NoiseException) {
            hasFailed = true
            throw failure
        }
    }

    private companion object {
        val NO_ASSOCIATED_DATA = ByteArray(0)
    }
}
