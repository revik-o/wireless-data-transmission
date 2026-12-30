package com.revik.wdt.crypto

import com.revik.wdt.protocol.identity.DeviceFingerprint
import java.io.Closeable

class StaticKeyPair private constructor(
    internal val keyPair: X25519KeyPair,
) : Closeable {
    val publicKey: ByteArray get() = keyPair.publicKey.copyOf()

    val fingerprint: DeviceFingerprint = PublicKeyFingerprint.of(keyPair.publicKey)

    fun copy(): StaticKeyPair = StaticKeyPair(keyPair.copy())

    override fun close() = keyPair.close()

    override fun toString(): String = "StaticKeyPair(${fingerprint.text})"

    companion object {
        fun generate(): StaticKeyPair = StaticKeyPair(X25519KeyPair.generate())

        fun fromPrivateKey(privateKey: ByteArray): StaticKeyPair =
            StaticKeyPair(X25519KeyPair.fromPrivateKey(privateKey))
    }
}
