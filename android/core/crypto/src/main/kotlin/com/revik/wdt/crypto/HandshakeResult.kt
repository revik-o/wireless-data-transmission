package com.revik.wdt.crypto

import com.revik.wdt.protocol.identity.DeviceFingerprint
import java.io.Closeable
import java.security.SecureRandom

class HandshakeResult private constructor(
    val transportKeys: TransportKeys,
    private val hashBytes: ByteArray,
    private val remoteKeyBytes: ByteArray,
    private val role: NoiseRole,
) : Closeable {
    private val exchangeHash = SingleUseSecret(hashBytes.copyOf())

    internal val handshakeHash: ByteArray get() = hashBytes.copyOf()

    val remoteStaticPublicKey: ByteArray get() = remoteKeyBytes.copyOf()

    val remoteFingerprint: DeviceFingerprint get() = PublicKeyFingerprint.of(remoteKeyBytes)

    fun startSasExchange(): SasExchange = exchangeFrom { SecureRandom() }

    internal fun startSasExchangeWith(createRandomSource: () -> SecureRandom): SasExchange =
        exchangeFrom(createRandomSource)

    override fun close() {
        exchangeHash.close()
        transportKeys.close()
    }

    private fun exchangeFrom(createRandomSource: () -> SecureRandom): SasExchange =
        exchangeHash.spending(discard = SasExchange::close) { handshakeHash ->
            val randomSource =
                runCatching(createRandomSource).getOrElse {
                    throw CryptoException(CryptoFailure.RANDOM_GENERATOR_FAILED)
                }
            when (role) {
                NoiseRole.INITIATOR -> SasInitiator(handshakeHash, randomSource)
                NoiseRole.RESPONDER -> SasResponder(handshakeHash, randomSource)
            }
        }

    internal class Builder {
        private var transportKeys: TransportKeys? = null
        private var handshakeHash: ByteArray? = null
        private var remoteStaticPublicKey: ByteArray? = null
        private var role: NoiseRole? = null

        fun role(role: NoiseRole) = apply { this.role = role }

        fun transportKeys(transportKeys: TransportKeys) = apply { this.transportKeys = transportKeys }

        fun handshakeHash(handshakeHash: ByteArray) = apply { this.handshakeHash = handshakeHash.copyOf() }

        fun remoteStaticPublicKey(remoteStaticPublicKey: ByteArray) =
            apply { this.remoteStaticPublicKey = remoteStaticPublicKey.copyOf() }

        fun build() =
            HandshakeResult(
                transportKeys = requireNotNull(transportKeys) { "transportKeys is required" },
                hashBytes = requireNotNull(handshakeHash) { "handshakeHash is required" },
                remoteKeyBytes = requireNotNull(remoteStaticPublicKey) { "remoteStaticPublicKey is required" },
                role = requireNotNull(role) { "role is required" },
            )
    }

    internal companion object {
        fun builder() = Builder()
    }
}
