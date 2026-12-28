package com.revik.wdt.crypto

import java.io.Closeable

class TransportKeys internal constructor(
    sendKey: ByteArray,
    receiveKey: ByteArray,
) : Closeable {
    private val sendSecret = SecretBytes(sendKey, CryptoFailure.CLOSED)
    private val receiveSecret = SecretBytes(receiveKey, CryptoFailure.CLOSED)

    internal fun usingSendKey(operation: (ByteArray) -> ByteArray): ByteArray = sendSecret.reading(operation)

    internal fun usingReceiveKey(operation: (ByteArray) -> ByteArray): ByteArray = receiveSecret.reading(operation)

    override fun close() {
        sendSecret.close()
        receiveSecret.close()
    }
}
