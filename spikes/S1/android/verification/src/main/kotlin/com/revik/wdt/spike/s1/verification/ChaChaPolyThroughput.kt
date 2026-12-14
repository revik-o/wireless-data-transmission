package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.noise.CipherState

class ChaChaPolyThroughput(private val settings: ThroughputSettings) {
    class Result(val encryptMebibytesPerSecond: Double, val decryptMebibytesPerSecond: Double, val combinedMebibytesPerSecond: Double)

    fun measure(): Result {
        val key = ByteArray(32) { position -> position.toByte() }
        val message = ByteArray(settings.chaChaMessageBytes) { position -> (position * 7).toByte() }
        val noAssociatedData = ByteArray(0)
        val sender = CipherState()
        val receiver = CipherState()
        sender.initializeKey(key)
        receiver.initializeKey(key)
        repeat(settings.chaChaWarmUpMessages) { warmUpIndex ->
            receiver.decryptWithAssociatedData(noAssociatedData, sender.encryptWithAssociatedData(noAssociatedData, message))
        }
        val encryptRates = mutableListOf<Double>()
        val decryptRates = mutableListOf<Double>()
        val combinedRates = mutableListOf<Double>()
        repeat(settings.repeatedRuns) { runIndex ->
            var encryptNanoseconds = 0L
            var decryptNanoseconds = 0L
            repeat(settings.chaChaMessagesPerRun) { messageIndex ->
                val encryptStart = System.nanoTime()
                val ciphertext = sender.encryptWithAssociatedData(noAssociatedData, message)
                val decryptStart = System.nanoTime()
                receiver.decryptWithAssociatedData(noAssociatedData, ciphertext)
                val decryptEnd = System.nanoTime()
                encryptNanoseconds += decryptStart - encryptStart
                decryptNanoseconds += decryptEnd - decryptStart
            }
            val mebibytes = settings.chaChaMessagesPerRun.toDouble() * settings.chaChaMessageBytes / ThroughputSettings.BYTES_PER_MEBIBYTE
            encryptRates.add(mebibytes / (encryptNanoseconds / NANOSECONDS_PER_SECOND))
            decryptRates.add(mebibytes / (decryptNanoseconds / NANOSECONDS_PER_SECOND))
            combinedRates.add(mebibytes / ((encryptNanoseconds + decryptNanoseconds) / NANOSECONDS_PER_SECOND))
        }
        return Result(
            MedianCalculator.median(encryptRates),
            MedianCalculator.median(decryptRates),
            MedianCalculator.median(combinedRates),
        )
    }

    private companion object {
        const val NANOSECONDS_PER_SECOND = 1_000_000_000.0
    }
}
