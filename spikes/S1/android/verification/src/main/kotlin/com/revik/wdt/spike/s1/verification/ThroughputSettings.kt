package com.revik.wdt.spike.s1.verification

class ThroughputSettings(
    val chaChaMessageBytes: Int = 60000,
    val chaChaMessagesPerRun: Int = 300,
    val chaChaWarmUpMessages: Int = 200,
    val blake3TotalBytes: Int = 16 * BYTES_PER_MEBIBYTE,
    val blake3BufferBytes: Int = BYTES_PER_MEBIBYTE,
    val repeatedRuns: Int = 5,
    val handshakeRuns: Int = 20,
    val handshakeWarmUpRuns: Int = 200,
) {
    companion object {
        const val BYTES_PER_MEBIBYTE = 1024 * 1024
    }
}
