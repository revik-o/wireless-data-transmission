package com.revik.wdt.spike.s3.measure

import com.revik.wdt.spike.s3.wire.SessionHeader
import com.revik.wdt.spike.s3.wire.SpikeContract
import java.util.Locale

class RunReport private constructor(
    val role: PeerRole,
    val header: SessionHeader,
    val wallMilliseconds: Double,
    val cpu: CpuUsage.Milliseconds,
    val flushMilliseconds: Double,
    val digestMilliseconds: Double,
) {
    val mebibytesPerSecond: Double
        get() = header.totalBytes.toDouble() / SpikeContract.BYTES_PER_MEBIBYTE / (wallMilliseconds / MILLISECONDS_PER_SECOND)

    fun toJsonLine(): String =
        "{" +
            "\"role\":\"${role.jsonName}\"," +
            "\"totalBytes\":${header.totalBytes}," +
            "\"chunkBytes\":${header.chunkBytes}," +
            "\"streams\":${header.streamCount}," +
            "\"batch\":${header.batchChunks}," +
            "\"flush\":\"${header.flushMode.commandLineName}\"," +
            "\"wallMilliseconds\":${thousandths(wallMilliseconds)}," +
            "\"mebibytesPerSecond\":${thousandths(mebibytesPerSecond)}," +
            "\"userCpuMilliseconds\":${cpu.user}," +
            "\"systemCpuMilliseconds\":${cpu.system}," +
            "\"flushMilliseconds\":${thousandths(flushMilliseconds)}," +
            "\"digestMilliseconds\":${thousandths(digestMilliseconds)}" +
            "}"

    class Builder {
        private var role: PeerRole? = null
        private var header: SessionHeader? = null
        private var wallMilliseconds = 0.0
        private var cpu: CpuUsage.Milliseconds? = null
        private var flushMilliseconds = 0.0
        private var digestMilliseconds = 0.0

        fun role(role: PeerRole) = apply { this.role = role }

        fun header(header: SessionHeader) = apply { this.header = header }

        fun wallMilliseconds(wallMilliseconds: Double) = apply { this.wallMilliseconds = wallMilliseconds }

        fun cpu(cpu: CpuUsage.Milliseconds) = apply { this.cpu = cpu }

        fun flushMilliseconds(flushMilliseconds: Double) = apply { this.flushMilliseconds = flushMilliseconds }

        fun digestMilliseconds(digestMilliseconds: Double) = apply { this.digestMilliseconds = digestMilliseconds }

        fun build() =
            RunReport(
                role = requireNotNull(role) { "role is required" },
                header = requireNotNull(header) { "header is required" },
                wallMilliseconds = wallMilliseconds,
                cpu = requireNotNull(cpu) { "cpu is required" },
                flushMilliseconds = flushMilliseconds,
                digestMilliseconds = digestMilliseconds,
            )
    }

    companion object {
        private const val MILLISECONDS_PER_SECOND = 1000.0

        fun builder() = Builder()

        private fun thousandths(value: Double): String = String.format(Locale.ROOT, "%.3f", value)
    }
}
