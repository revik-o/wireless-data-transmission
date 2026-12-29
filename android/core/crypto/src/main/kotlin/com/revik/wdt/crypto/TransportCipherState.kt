package com.revik.wdt.crypto

import org.bouncycastle.crypto.InvalidCipherTextException
import java.io.Closeable

private const val FORBIDDEN_COUNTER = ULong.MAX_VALUE

internal class TransportCipherState(
    private val secret: SecretBytes,
    private var counter: ULong = 0uL,
) : Closeable {
    private var isDisabled = false
    private var isClosed = false

    @Synchronized
    fun <R> processingRecord(
        failure: CryptoFailure,
        operation: (ByteArray, ULong) -> R,
    ): R {
        requireUsable()
        var hasSucceeded = false
        try {
            val outcome = secret.reading({}) { key -> operation(key, counter) }
            counter++
            hasSucceeded = true
            return outcome
        } catch (expectedTamperedRecord: InvalidCipherTextException) {
            throw CryptoException(failure)
        } catch (expectedLibraryFailure: RuntimeException) {
            throw CryptoException(failure)
        } finally {
            if (!hasSucceeded) disable()
        }
    }

    @Synchronized
    override fun close() {
        isClosed = true
        secret.close()
    }

    private fun disable() {
        isDisabled = true
        secret.close()
    }

    private fun requireUsable() {
        val refusal =
            when {
                isClosed -> CryptoFailure.CLOSED
                isDisabled -> CryptoFailure.TRANSPORT_CIPHER_DISABLED
                counter == FORBIDDEN_COUNTER -> CryptoFailure.NONCE_EXHAUSTED
                else -> null
            }
        if (refusal != null) throw CryptoException(refusal)
    }
}
