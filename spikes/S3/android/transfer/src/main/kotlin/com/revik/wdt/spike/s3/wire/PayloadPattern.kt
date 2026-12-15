package com.revik.wdt.spike.s3.wire

import org.bouncycastle.crypto.digests.Blake3Digest

class PayloadPattern {
    private val repeatedPeriod =
        ByteArray(PERIOD_BYTES * REPETITIONS) { index -> payloadByte(index.toLong()) }

    fun fill(fileOffset: Long, destination: ByteArray, length: Int) {
        var position = (fileOffset % PERIOD_BYTES).toInt()
        var written = 0
        while (written < length) {
            val run = minOf(length - written, repeatedPeriod.size - position)
            System.arraycopy(repeatedPeriod, position, destination, written, run)
            written += run
            position = (position + run) % PERIOD_BYTES
        }
    }

    fun expectedDigest(totalBytes: Long): ByteArray {
        val digest = Blake3Digest()
        val buffer = ByteArray(SpikeContract.BYTES_PER_MEBIBYTE.toInt())
        var offset = 0L
        while (offset < totalBytes) {
            val length = minOf(totalBytes - offset, buffer.size.toLong()).toInt()
            fill(offset, buffer, length)
            digest.update(buffer, 0, length)
            offset += length
        }
        val output = ByteArray(SpikeContract.DIGEST_BYTES)
        digest.doFinal(output, 0)
        return output
    }

    companion object {
        private const val PERIOD_BYTES = SpikeContract.PAYLOAD_MODULUS.toInt()
        private const val REPETITIONS = 260

        fun payloadByte(index: Long): Byte =
            (((index % SpikeContract.PAYLOAD_MODULUS) * SpikeContract.PAYLOAD_MULTIPLIER + SpikeContract.PAYLOAD_OFFSET) %
                SpikeContract.PAYLOAD_MODULUS).toByte()
    }
}
