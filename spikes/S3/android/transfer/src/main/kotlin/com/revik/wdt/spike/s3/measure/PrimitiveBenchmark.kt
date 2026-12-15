package com.revik.wdt.spike.s3.measure

import com.revik.wdt.spike.s3.noise.CipherState
import com.revik.wdt.spike.s3.noise.NoiseTransport
import com.revik.wdt.spike.s3.wire.SpikeContract
import org.bouncycastle.crypto.digests.Blake3Digest
import java.util.Locale
import java.util.concurrent.TimeUnit

class PrimitiveBenchmark(
    private val warmupMilliseconds: Long = DEFAULT_WARMUP_MILLISECONDS,
    private val windowMilliseconds: Long = DEFAULT_WINDOW_MILLISECONDS,
    private val windowCount: Int = DEFAULT_WINDOW_COUNT,
) {
    class Result private constructor(
        val encryptMebibytesPerSecond: Double,
        val decryptMebibytesPerSecond: Double,
        val blake3MebibytesPerSecond: Double,
    ) {
        val computedEncryptThenHashMebibytesPerSecond: Double
            get() = 1.0 / (1.0 / encryptMebibytesPerSecond + 1.0 / blake3MebibytesPerSecond)

        fun toJsonLine(): String =
            "{" +
                "\"chaCha20Poly1305EncryptMebibytesPerSecond\":${format(encryptMebibytesPerSecond)}," +
                "\"chaCha20Poly1305DecryptMebibytesPerSecond\":${format(decryptMebibytesPerSecond)}," +
                "\"blake3MebibytesPerSecond\":${format(blake3MebibytesPerSecond)}," +
                "\"computedEncryptThenHashMebibytesPerSecond\":${format(computedEncryptThenHashMebibytesPerSecond)}" +
                "}"

        private fun format(value: Double): String = String.format(Locale.ROOT, "%.1f", value)

        class Builder {
            private var encryptMebibytesPerSecond = 0.0
            private var decryptMebibytesPerSecond = 0.0
            private var blake3MebibytesPerSecond = 0.0

            fun encryptMebibytesPerSecond(value: Double) = apply { encryptMebibytesPerSecond = value }

            fun decryptMebibytesPerSecond(value: Double) = apply { decryptMebibytesPerSecond = value }

            fun blake3MebibytesPerSecond(value: Double) = apply { blake3MebibytesPerSecond = value }

            fun build() = Result(encryptMebibytesPerSecond, decryptMebibytesPerSecond, blake3MebibytesPerSecond)
        }

        companion object {
            fun builder() = Builder()
        }
    }

    fun run(): Result {
        val cipherWindows = (0 until windowCount + 1).map { windowIndex -> measureCipherWindow(if (windowIndex == 0) warmupMilliseconds else windowMilliseconds) }.drop(1)
        val hashWindows = (0 until windowCount + 1).map { windowIndex -> measureHashWindow(if (windowIndex == 0) warmupMilliseconds else windowMilliseconds) }.drop(1)
        return Result.builder()
            .encryptMebibytesPerSecond(median(cipherWindows.map { window -> window.first }))
            .decryptMebibytesPerSecond(median(cipherWindows.map { window -> window.second }))
            .blake3MebibytesPerSecond(median(hashWindows))
            .build()
    }

    private fun measureCipherWindow(durationMilliseconds: Long): Pair<Double, Double> {
        val key = ByteArray(SpikeContract.TRANSPORT_TAG_BYTES * 2) { index -> index.toByte() }
        val transport = NoiseTransport(CipherState().apply { initializeKey(key) }, CipherState().apply { initializeKey(key) }, ByteArray(0))
        val plaintext = ByteArray(SpikeContract.MAXIMUM_PLAINTEXT_BYTES) { index -> index.toByte() }
        var encryptNanoseconds = 0L
        var decryptNanoseconds = 0L
        var processedBytes = 0L
        val deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(durationMilliseconds)
        while (System.nanoTime() < deadline) {
            val encryptStarted = System.nanoTime()
            val ciphertext = transport.encrypt(plaintext)
            val encryptFinished = System.nanoTime()
            transport.decrypt(ciphertext)
            decryptNanoseconds += System.nanoTime() - encryptFinished
            encryptNanoseconds += encryptFinished - encryptStarted
            processedBytes += plaintext.size
        }
        return Pair(rate(processedBytes, encryptNanoseconds), rate(processedBytes, decryptNanoseconds))
    }

    private fun measureHashWindow(durationMilliseconds: Long): Double {
        val digest = Blake3Digest()
        val block = ByteArray(SpikeContract.BYTES_PER_MEBIBYTE.toInt()) { index -> index.toByte() }
        var processedBytes = 0L
        val started = System.nanoTime()
        val deadline = started + TimeUnit.MILLISECONDS.toNanos(durationMilliseconds)
        while (System.nanoTime() < deadline) {
            digest.update(block, 0, block.size)
            processedBytes += block.size
        }
        return rate(processedBytes, System.nanoTime() - started)
    }

    private fun rate(bytes: Long, nanoseconds: Long): Double =
        bytes.toDouble() / SpikeContract.BYTES_PER_MEBIBYTE / (nanoseconds.toDouble() / TimeUnit.SECONDS.toNanos(1))

    private fun median(values: List<Double>): Double = values.sorted()[values.size / 2]

    private companion object {
        const val DEFAULT_WARMUP_MILLISECONDS = 1000L
        const val DEFAULT_WINDOW_MILLISECONDS = 2000L
        const val DEFAULT_WINDOW_COUNT = 3
    }
}
