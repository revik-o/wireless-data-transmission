package com.revik.wdt.spike.s3.measure

import com.revik.wdt.spike.s3.wire.SpikeContract
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.util.Locale
import java.util.concurrent.TimeUnit

class FileFlushBenchmark(private val directory: File) {
    class Result private constructor(
        val writeMebibytes: Int,
        val syncEveryWrites: Int,
        val totalMebibytes: Int,
        val wallMilliseconds: Double,
        val syncMilliseconds: Double,
        val syncCount: Int,
    ) {
        fun toJsonLine(): String =
            "{" +
                "\"writeMebibytes\":$writeMebibytes," +
                "\"syncEveryWrites\":$syncEveryWrites," +
                "\"totalMebibytes\":$totalMebibytes," +
                "\"syncCount\":$syncCount," +
                "\"wallMilliseconds\":${String.format(Locale.ROOT, "%.1f", wallMilliseconds)}," +
                "\"syncMilliseconds\":${String.format(Locale.ROOT, "%.1f", syncMilliseconds)}," +
                "\"mebibytesPerSecond\":${String.format(Locale.ROOT, "%.1f", totalMebibytes / (wallMilliseconds / MILLISECONDS_PER_SECOND))}" +
                "}"


        class Builder {
            private var writeMebibytes = 0
            private var syncEveryWrites = 0
            private var totalMebibytes = 0
            private var wallMilliseconds = 0.0
            private var syncMilliseconds = 0.0
            private var syncCount = 0

            fun writeMebibytes(value: Int) = apply { writeMebibytes = value }

            fun syncEveryWrites(value: Int) = apply { syncEveryWrites = value }

            fun totalMebibytes(value: Int) = apply { totalMebibytes = value }

            fun wallMilliseconds(value: Double) = apply { wallMilliseconds = value }

            fun syncMilliseconds(value: Double) = apply { syncMilliseconds = value }

            fun syncCount(value: Int) = apply { syncCount = value }

            fun build() = Result(writeMebibytes, syncEveryWrites, totalMebibytes, wallMilliseconds, syncMilliseconds, syncCount)
        }

        companion object {
            fun builder() = Builder()
        }    }

    fun run(totalMebibytes: Int, writeMebibytes: Int, syncEveryWrites: Int): Result {
        val file = File(directory, "s3-flush-benchmark.bin")
        val block = ByteBuffer.allocate(writeMebibytes * SpikeContract.BYTES_PER_MEBIBYTE.toInt())
        var syncNanoseconds = 0L
        var syncCount = 0
        val started = System.nanoTime()
        try {
            RandomAccessFile(file, "rw").use { randomAccessFile ->
                randomAccessFile.setLength(0)
                val channel = randomAccessFile.channel
                var position = 0L
                for (writeIndex in 1..totalMebibytes / writeMebibytes) {
                    block.clear()
                    while (block.hasRemaining()) {
                        position += channel.write(block, position)
                    }
                    if (syncEveryWrites > 0 && writeIndex % syncEveryWrites == 0) {
                        val syncStarted = System.nanoTime()
                        channel.force(false)
                        syncNanoseconds += System.nanoTime() - syncStarted
                        syncCount += 1
                    }
                }
            }
        } finally {
            file.delete()
        }
        return Result.builder()
            .writeMebibytes(writeMebibytes)
            .syncEveryWrites(syncEveryWrites)
            .totalMebibytes(totalMebibytes)
            .wallMilliseconds((System.nanoTime() - started).toDouble() / TimeUnit.MILLISECONDS.toNanos(1))
            .syncMilliseconds(syncNanoseconds.toDouble() / TimeUnit.MILLISECONDS.toNanos(1))
            .syncCount(syncCount)
            .build()
    }

    private companion object {
        const val MILLISECONDS_PER_SECOND = 1000.0
    }
}
