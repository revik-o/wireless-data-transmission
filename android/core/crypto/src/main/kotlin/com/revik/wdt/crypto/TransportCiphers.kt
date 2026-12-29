package com.revik.wdt.crypto

import java.io.Closeable

class TransportCiphers internal constructor(
    val sendingCipher: SendingCipher,
    val receivingCipher: ReceivingCipher,
) : Closeable {
    override fun close() {
        sendingCipher.close()
        receivingCipher.close()
    }
}
