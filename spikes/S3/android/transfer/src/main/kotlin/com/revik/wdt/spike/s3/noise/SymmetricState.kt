package com.revik.wdt.spike.s3.noise

class SymmetricState(protocolName: String) {
    private val cipherState = CipherState()
    private var chainingKey: ByteArray
    var handshakeHash: ByteArray
        private set

    init {
        val nameBytes = protocolName.toByteArray(Charsets.US_ASCII)
        handshakeHash =
            if (nameBytes.size <= NoiseConstants.HASH_LENGTH_BYTES) {
                nameBytes.copyOf(NoiseConstants.HASH_LENGTH_BYTES)
            } else {
                NoiseHashFunctions.hash(nameBytes)
            }
        chainingKey = handshakeHash
    }

    val hasKey: Boolean
        get() = cipherState.hasKey

    fun mixKey(inputKeyMaterial: ByteArray) {
        val (nextChainingKey, temporaryKey) = NoiseHashFunctions.hkdfTwoOutputs(chainingKey, inputKeyMaterial)
        chainingKey = nextChainingKey
        cipherState.initializeKey(temporaryKey)
    }

    fun mixHash(data: ByteArray) {
        handshakeHash = NoiseHashFunctions.hash(handshakeHash, data)
    }

    fun encryptAndHash(plaintext: ByteArray): ByteArray {
        val ciphertext = cipherState.encryptWithAssociatedData(handshakeHash, plaintext)
        mixHash(ciphertext)
        return ciphertext
    }

    fun decryptAndHash(ciphertext: ByteArray): ByteArray {
        val plaintext = cipherState.decryptWithAssociatedData(handshakeHash, ciphertext)
        mixHash(ciphertext)
        return plaintext
    }

    fun split(): Pair<CipherState, CipherState> {
        val (firstKey, secondKey) = NoiseHashFunctions.hkdfTwoOutputs(chainingKey, ByteArray(0))
        val firstCipherState = CipherState()
        val secondCipherState = CipherState()
        firstCipherState.initializeKey(firstKey)
        secondCipherState.initializeKey(secondKey)
        return Pair(firstCipherState, secondCipherState)
    }
}
