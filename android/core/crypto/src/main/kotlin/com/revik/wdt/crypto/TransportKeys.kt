package com.revik.wdt.crypto

import java.io.Closeable

class TransportKeys internal constructor(
    sendKey: ByteArray,
    receiveKey: ByteArray,
) : Closeable {
    private var secretsNotTaken: Pair<SecretBytes, SecretBytes>? =
        SecretBytes(sendKey, CryptoFailure.CLOSED) to SecretBytes(receiveKey, CryptoFailure.CLOSED)
    private var isClosed = false

    @Synchronized
    fun takeCiphers(): TransportCiphers {
        val (sendSecret, receiveSecret) = requireSecrets()
        val ciphers =
            TransportCiphers(
                SendingCipher(TransportCipherState(sendSecret)),
                ReceivingCipher(TransportCipherState(receiveSecret)),
            )
        secretsNotTaken = null
        return ciphers
    }

    @Synchronized
    internal fun usingSendKey(operation: (ByteArray) -> ByteArray): ByteArray =
        requireSecrets().first.reading(operation)

    @Synchronized
    internal fun usingReceiveKey(operation: (ByteArray) -> ByteArray): ByteArray =
        requireSecrets().second.reading(operation)

    @Synchronized
    override fun close() {
        isClosed = true
        secretsNotTaken?.let { (sendSecret, receiveSecret) ->
            sendSecret.close()
            receiveSecret.close()
        }
        secretsNotTaken = null
    }

    private fun requireSecrets(): Pair<SecretBytes, SecretBytes> {
        if (isClosed) throw CryptoException(CryptoFailure.CLOSED)
        return secretsNotTaken ?: throw CryptoException(CryptoFailure.TRANSPORT_KEYS_ALREADY_TAKEN)
    }
}
