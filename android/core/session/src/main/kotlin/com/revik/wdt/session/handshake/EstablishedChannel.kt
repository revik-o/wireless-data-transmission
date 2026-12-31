package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.SasExchange
import com.revik.wdt.crypto.TransportCiphers
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.trust.LocalTrustView
import java.io.Closeable

internal class EstablishedChannel(
    val connection: ByteConnection,
    val ciphers: TransportCiphers,
    private val handshakeResult: HandshakeResult,
    val trustView: LocalTrustView,
    val clock: MonotonicClock,
    val deviceHelloExchangedAtMilliseconds: Long,
) : Closeable {
    val remoteFingerprint: DeviceFingerprint get() = handshakeResult.remoteFingerprint

    fun startSasExchange(): SasExchange = handshakeResult.startSasExchange()

    override fun close() =
        Closeable(connection::close).use {
            ciphers.close()
            handshakeResult.close()
        }
}
