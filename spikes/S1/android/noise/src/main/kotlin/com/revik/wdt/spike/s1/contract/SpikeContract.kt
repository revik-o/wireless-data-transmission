package com.revik.wdt.spike.s1.contract

object SpikeContract {
    val PROLOGUE: ByteArray = "WDT-spike-S1".toByteArray(Charsets.US_ASCII)
    val PING_MESSAGE: ByteArray = "ping".toByteArray(Charsets.US_ASCII)
    val PONG_MESSAGE: ByteArray = "pong".toByteArray(Charsets.US_ASCII)
    val DONE_MESSAGE: ByteArray = "done".toByteArray(Charsets.US_ASCII)
    val EMPTY_PAYLOAD = ByteArray(0)
    const val BULK_MESSAGE_COUNT = 1000
    const val BULK_MESSAGE_BYTES = 60000
    const val DIGEST_BYTES = 32
    const val SOCKET_READ_TIMEOUT_MILLISECONDS = 30_000
    const val SOCKET_CONNECT_TIMEOUT_MILLISECONDS = 10_000
}
