package com.revik.wdt.crypto

import org.bouncycastle.crypto.digests.SHA256Digest
import org.bouncycastle.crypto.macs.HMac
import org.bouncycastle.crypto.params.KeyParameter

internal object NoiseKeyDerivation {
    fun derive(
        chainingKey: ByteArray,
        inputKeyMaterial: ByteArray,
    ): DerivedKeys {
        val pseudorandomKey = authenticate(chainingKey, inputKeyMaterial)
        try {
            val first = authenticate(pseudorandomKey, byteArrayOf(1))
            val second = authenticate(pseudorandomKey, first, byteArrayOf(2))
            return DerivedKeys(first, second)
        } finally {
            pseudorandomKey.fill(0)
        }
    }

    private fun authenticate(
        key: ByteArray,
        vararg inputs: ByteArray,
    ): ByteArray {
        val keyParameter = KeyParameter(key)
        val authenticator = HMac(SHA256Digest())
        authenticator.init(keyParameter)
        keyParameter.key.fill(0)
        inputs.forEach { input -> authenticator.update(input, 0, input.size) }
        val code = ByteArray(authenticator.macSize)
        authenticator.doFinal(code, 0)
        return code
    }
}
