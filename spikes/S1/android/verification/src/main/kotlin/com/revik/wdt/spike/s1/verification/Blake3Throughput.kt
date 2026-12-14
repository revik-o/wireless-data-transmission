package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.noise.HexCodec
import org.bouncycastle.crypto.digests.Blake3Digest

class Blake3Throughput(private val settings: ThroughputSettings) {
    class Result(val mebibytesPerSecond: Double, val digestHexadecimal: String)

    fun measure(): Result {
        val buffer = ByteArray(settings.blake3BufferBytes) { position -> position.toByte() }
        var digest = hashOnce(buffer)
        val rates = mutableListOf<Double>()
        repeat(settings.repeatedRuns) { runIndex ->
            val start = System.nanoTime()
            digest = hashOnce(buffer)
            val elapsedSeconds = (System.nanoTime() - start) / NANOSECONDS_PER_SECOND
            rates.add(settings.blake3TotalBytes.toDouble() / ThroughputSettings.BYTES_PER_MEBIBYTE / elapsedSeconds)
        }
        return Result(MedianCalculator.median(rates), HexCodec.encode(digest))
    }

    private fun hashOnce(buffer: ByteArray): ByteArray {
        val output = ByteArray(DIGEST_LENGTH_BYTES)
        val digest = Blake3Digest(output.size * Byte.SIZE_BITS)
        repeat(settings.blake3TotalBytes / buffer.size) { chunkIndex ->
            digest.update(buffer, 0, buffer.size)
        }
        digest.doFinal(output, 0)
        return output
    }

    private companion object {
        const val NANOSECONDS_PER_SECOND = 1_000_000_000.0
        const val DIGEST_LENGTH_BYTES = 32
    }
}
