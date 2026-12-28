package com.revik.wdt.crypto

import java.io.Closeable

abstract class NoiseHandshake internal constructor() : Closeable {
    internal abstract val exchange: NoiseXxHandshake

    fun remoteStaticPublicKey(): ByteArray? = exchange.remoteStaticPublicKey()

    fun split(): HandshakeResult = exchange.split()

    override fun close() = exchange.close()
}
