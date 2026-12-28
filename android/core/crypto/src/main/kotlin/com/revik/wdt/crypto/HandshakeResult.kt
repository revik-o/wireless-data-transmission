package com.revik.wdt.crypto

import com.revik.wdt.protocol.identity.DeviceFingerprint
import java.io.Closeable

class HandshakeResult private constructor(
    val transportKeys: TransportKeys,
    private val hashBytes: ByteArray,
    private val remoteKeyBytes: ByteArray,
) : Closeable {
    val handshakeHash: ByteArray get() = hashBytes.copyOf()

    val remoteStaticPublicKey: ByteArray get() = remoteKeyBytes.copyOf()

    val remoteFingerprint: DeviceFingerprint get() = PublicKeyFingerprint.of(remoteKeyBytes)

    fun sasCode(): SasCode = SasCode.fromHandshakeHash(hashBytes)

    override fun close() = transportKeys.close()

    internal class Builder {
        private var transportKeys: TransportKeys? = null
        private var handshakeHash: ByteArray? = null
        private var remoteStaticPublicKey: ByteArray? = null

        fun transportKeys(transportKeys: TransportKeys) = apply { this.transportKeys = transportKeys }

        fun handshakeHash(handshakeHash: ByteArray) = apply { this.handshakeHash = handshakeHash.copyOf() }

        fun remoteStaticPublicKey(remoteStaticPublicKey: ByteArray) =
            apply { this.remoteStaticPublicKey = remoteStaticPublicKey.copyOf() }

        fun build() =
            HandshakeResult(
                transportKeys = requireNotNull(transportKeys) { "transportKeys is required" },
                hashBytes = requireNotNull(handshakeHash) { "handshakeHash is required" },
                remoteKeyBytes = requireNotNull(remoteStaticPublicKey) { "remoteStaticPublicKey is required" },
            )
    }

    internal companion object {
        fun builder() = Builder()
    }
}
