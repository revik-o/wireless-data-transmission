package com.revik.wdt.crypto

internal fun interface DiffieHellman {
    fun sharedSecret(
        keyPair: X25519KeyPair,
        remotePublicKey: ByteArray,
    ): ByteArray
}
