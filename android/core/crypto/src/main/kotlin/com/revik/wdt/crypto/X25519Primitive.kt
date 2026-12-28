package com.revik.wdt.crypto

import org.bouncycastle.crypto.params.X25519PrivateKeyParameters
import org.bouncycastle.crypto.params.X25519PublicKeyParameters

internal fun interface X25519Primitive {
    fun agree(
        privateKey: ByteArray,
        publicKey: ByteArray,
    ): ByteArray

    companion object {
        val lightweight =
            X25519Primitive { privateKey, publicKey ->
                val sharedSecret = ByteArray(KEY_LENGTH_BYTES)
                X25519PrivateKeyParameters(privateKey, 0)
                    .generateSecret(X25519PublicKeyParameters(publicKey, 0), sharedSecret, 0)
                sharedSecret
            }
    }
}
