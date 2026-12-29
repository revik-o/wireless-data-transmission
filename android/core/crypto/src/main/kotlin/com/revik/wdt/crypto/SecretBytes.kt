package com.revik.wdt.crypto

import java.io.Closeable

internal class SecretBytes(
    private val bytes: ByteArray,
    private val closedFailure: CryptoFailure,
) : Closeable {
    private var isClosed = false

    fun reading(operation: (ByteArray) -> ByteArray): ByteArray = reading({ outcome -> outcome.fill(0) }, operation)

    @Synchronized
    fun <R> reading(
        discard: (R) -> Unit,
        operation: (ByteArray) -> R,
    ): R {
        requireOpen()
        val outcome = operation(bytes)
        if (isClosed) discard(outcome)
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
