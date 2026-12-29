package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.intent.ConnectionIntent
import java.io.Closeable

class CompletedExchange internal constructor(
    val handshakeResult: HandshakeResult,
    val connectionIntent: ConnectionIntent,
) : Closeable {
    val remoteFingerprint: DeviceFingerprint get() = handshakeResult.remoteFingerprint

    override fun close() = handshakeResult.close()
}
