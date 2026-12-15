package com.revik.wdt.spike.s3.noise

import org.bouncycastle.crypto.digests.SHA256Digest
import org.bouncycastle.crypto.macs.HMac
import org.bouncycastle.crypto.params.KeyParameter

object NoiseHashFunctions {
    private const val FIRST_COUNTER: Byte = 1
    private const val SECOND_COUNTER: Byte = 2

    fun hash(vararg inputs: ByteArray): ByteArray {
        val digest = SHA256Digest()
        inputs.forEach { input -> digest.update(input, 0, input.size) }
        val output = ByteArray(NoiseConstants.HASH_LENGTH_BYTES)
        digest.doFinal(output, 0)
        return output
    }

    fun hmac(key: ByteArray, vararg inputs: ByteArray): ByteArray {
        val mac = HMac(SHA256Digest())
        mac.init(KeyParameter(key))
        inputs.forEach { input -> mac.update(input, 0, input.size) }
        val output = ByteArray(NoiseConstants.HASH_LENGTH_BYTES)
        mac.doFinal(output, 0)
        return output
    }

    fun hkdfTwoOutputs(chainingKey: ByteArray, inputKeyMaterial: ByteArray): Pair<ByteArray, ByteArray> {
        val temporaryKey = hmac(chainingKey, inputKeyMaterial)
        val firstOutput = hmac(temporaryKey, byteArrayOf(FIRST_COUNTER))
        val secondOutput = hmac(temporaryKey, firstOutput, byteArrayOf(SECOND_COUNTER))
        return Pair(firstOutput, secondOutput)
    }
}
