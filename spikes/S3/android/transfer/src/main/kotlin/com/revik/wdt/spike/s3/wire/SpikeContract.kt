package com.revik.wdt.spike.s3.wire

object SpikeContract {
    val PROLOGUE: ByteArray = "WDT-spike-S3".toByteArray(Charsets.US_ASCII)
    val EMPTY_PAYLOAD = ByteArray(0)
    const val MAXIMUM_NOISE_MESSAGE_BYTES = 65535
    const val TRANSPORT_TAG_BYTES = 16
    const val MAXIMUM_PLAINTEXT_BYTES = MAXIMUM_NOISE_MESSAGE_BYTES - TRANSPORT_TAG_BYTES
    const val SESSION_HEADER_BYTES = 24
    const val CHUNK_HEADER_BYTES = 12
    const val ACKNOWLEDGEMENT_BYTES = 8
    const val DIGEST_BYTES = 32
    const val MAXIMUM_UNACKNOWLEDGED_BATCHES = 2
    const val PAYLOAD_MULTIPLIER = 31L
    const val PAYLOAD_OFFSET = 7L
    const val PAYLOAD_MODULUS = 251L
    const val MAXIMUM_CHUNK_BYTES = 64L * 1024 * 1024
    const val MAXIMUM_STREAM_COUNT = 64
    const val BYTES_PER_MEBIBYTE = 1024L * 1024
    const val SOCKET_TIMEOUT_MILLISECONDS = 60_000
    const val CONNECT_TIMEOUT_MILLISECONDS = 5_000
    const val MESSAGE_QUEUE_CAPACITY = 64
}
