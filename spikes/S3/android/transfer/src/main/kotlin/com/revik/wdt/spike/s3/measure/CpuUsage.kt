package com.revik.wdt.spike.s3.measure

import java.io.File

class CpuUsage private constructor(private val userTicks: Long, private val systemTicks: Long) {
    class Milliseconds(val user: Long, val system: Long)

    fun since(earlier: CpuUsage): Milliseconds =
        Milliseconds(
            user = maxOf(0L, userTicks - earlier.userTicks) * MILLISECONDS_PER_TICK,
            system = maxOf(0L, systemTicks - earlier.systemTicks) * MILLISECONDS_PER_TICK,
        )

    companion object {
        private const val MILLISECONDS_PER_TICK = 10L
        private const val USER_TIME_FIELD_AFTER_COMMAND = 11
        private const val SYSTEM_TIME_FIELD_AFTER_COMMAND = 12

        fun sample(): CpuUsage = parse(File("/proc/self/stat").readText())

        fun parse(statistics: String): CpuUsage {
            val afterCommand = statistics.substring(statistics.lastIndexOf(')') + 1)
            val fields = afterCommand.trim().split(Regex("\\s+"))
            return CpuUsage(
                userTicks = fields[USER_TIME_FIELD_AFTER_COMMAND].toLong(),
                systemTicks = fields[SYSTEM_TIME_FIELD_AFTER_COMMAND].toLong(),
            )
        }
    }
}
