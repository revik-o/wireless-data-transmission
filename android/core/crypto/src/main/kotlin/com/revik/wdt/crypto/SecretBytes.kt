package com.revik.wdt.crypto

import java.io.Closeable

internal class SecretBytes(
    private val bytes: ByteArray,
    private val closedFailure: CryptoFailure,
) : Closeable {
    private var isClosed = false

    @Synchronized
    fun reading(operation: (ByteArray) -> ByteArray): ByteArray {
        requireOpen()
        val outcome = operation(bytes)
        if (isClosed) outcome.fill(0)
        requireOpen()
        return outcome
    }

    @Synchronized
    override fun close() {
        isClosed = true
        bytes.fill(0)
    }

    private fun requireOpen() {
        if (isClosed) throw CryptoException(closedFailure)
    }
}
