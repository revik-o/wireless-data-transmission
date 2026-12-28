package com.revik.wdt.crypto

internal class HandshakeMessageReader(
    private val message: ByteArray,
) {
    private var position = 0

    fun take(length: Int): ByteArray {
        if (length > message.size - position) throw CryptoException(CryptoFailure.HANDSHAKE_MESSAGE_LENGTH)
        val bytes = message.copyOfRange(position, position + length)
        position += length
        return bytes
    }

    fun takeRemaining(): ByteArray = take(message.size - position)
}
