package com.revik.wdt.crypto

import java.io.Closeable

internal class SingleUseSecret(
    private val secret: ByteArray,
) : Closeable {
    private var isSpent = false
    private var isClosed = false

    @Synchronized
    fun <R> reading(operation: (ByteArray) -> R): R {
        requireUsable()
        return operation(secret)
    }

    @Synchronized
    fun <R> spending(
        discard: (R) -> Unit = {},
        operation: (ByteArray) -> R,
    ): R {
        requireUsable()
        isSpent = true
        try {
            val outcome = operation(secret)
            if (isClosed) {
                discard(outcome)
                throw CryptoException(CryptoFailure.CLOSED)
            }
            return outcome
        } finally {
            secret.fill(0)
        }
    }

    @Synchronized
    override fun close() {
        isClosed = true
        secret.fill(0)
    }

    private fun requireUsable() {
        if (isClosed) throw CryptoException(CryptoFailure.CLOSED)
        if (isSpent) throw CryptoException(CryptoFailure.SAS_STEP_ALREADY_USED)
    }
}
