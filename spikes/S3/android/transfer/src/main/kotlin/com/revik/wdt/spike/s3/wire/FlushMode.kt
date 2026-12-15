package com.revik.wdt.spike.s3.wire

enum class FlushMode(val wireValue: Int, val commandLineName: String) {
    NONE(0, "none"),
    CHUNK(1, "chunk"),
    BATCH(2, "batch"),
    ;

    companion object {
        fun fromWireValue(wireValue: Long): FlushMode =
            entries.firstOrNull { flushMode -> flushMode.wireValue.toLong() == wireValue }
                ?: throw SpikeProtocolException("unknown flush mode $wireValue")

        fun fromCommandLineName(commandLineName: String): FlushMode =
            entries.firstOrNull { flushMode -> flushMode.commandLineName == commandLineName }
                ?: throw IllegalArgumentException("unknown flush mode $commandLineName")
    }
}
