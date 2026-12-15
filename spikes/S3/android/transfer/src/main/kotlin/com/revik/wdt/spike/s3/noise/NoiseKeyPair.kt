package com.revik.wdt.spike.s3.noise

import org.bouncycastle.crypto.params.X25519PrivateKeyParameters
import java.security.SecureRandom

class NoiseKeyPair(val privateKey: ByteArray, val publicKey: ByteArray) {
    companion object {
        fun fromPrivateKey(privateKey: ByteArray): NoiseKeyPair {
            val publicKey = X25519PrivateKeyParameters(privateKey, 0).generatePublicKey().encoded
            return NoiseKeyPair(privateKey.copyOf(), publicKey)
        }

        fun generate(secureRandom: SecureRandom): NoiseKeyPair {
            val privateKey = ByteArray(NoiseConstants.KEY_LENGTH_BYTES)
            secureRandom.nextBytes(privateKey)
            return fromPrivateKey(privateKey)
        }
    }
}
