package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.noise.HexCodec
import org.bouncycastle.crypto.digests.Blake3Digest

object Blake3VectorSuite {
    private const val INPUT_PATTERN_MODULUS = 251
    private const val DIGEST_LENGTH_BYTES = 32

    fun run(): String {
        val vectors = VectorResource.load("blake3.properties")
        val caseCount = VectorResource.require(vectors, "case.count").toInt()
        for (caseIndex in 0 until caseCount) {
            val inputLength = VectorResource.require(vectors, "case.$caseIndex.input_length").toInt()
            val expectedHash = VectorResource.require(vectors, "case.$caseIndex.hash")
            val input = ByteArray(inputLength) { position -> (position % INPUT_PATTERN_MODULUS).toByte() }
            val digest = Blake3Digest(DIGEST_LENGTH_BYTES * Byte.SIZE_BITS)
            digest.update(input, 0, input.size)
            val output = ByteArray(DIGEST_LENGTH_BYTES)
            digest.doFinal(output, 0)
            if (HexCodec.encode(output) != expectedHash) {
                throw VerificationException("BLAKE3 input length $inputLength differs")
            }
        }
        return "BLAKE3 official vectors match ($caseCount input lengths)"
    }
}
