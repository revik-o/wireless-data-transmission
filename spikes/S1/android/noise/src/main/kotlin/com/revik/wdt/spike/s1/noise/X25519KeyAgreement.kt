package com.revik.wdt.spike.s1.noise

import org.bouncycastle.crypto.agreement.X25519Agreement
import org.bouncycastle.crypto.params.X25519PrivateKeyParameters
import org.bouncycastle.crypto.params.X25519PublicKeyParameters

object X25519KeyAgreement {
    fun calculate(privateKey: ByteArray, publicKey: ByteArray): ByteArray {
        val agreement = X25519Agreement()
        agreement.init(X25519PrivateKeyParameters(privateKey, 0))
        val sharedSecret = ByteArray(agreement.agreementSize)
        try {
            agreement.calculateAgreement(X25519PublicKeyParameters(publicKey, 0), sharedSecret, 0)
        } catch (failure: IllegalStateException) {
            throw NoiseException("X25519 agreement rejected the remote public key", failure)
        }
        return sharedSecret
    }
}
