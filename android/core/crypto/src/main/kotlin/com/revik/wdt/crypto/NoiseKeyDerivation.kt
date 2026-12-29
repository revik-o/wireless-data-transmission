package com.revik.wdt.crypto

import org.bouncycastle.crypto.digests.SHA256Digest
import org.bouncycastle.crypto.macs.HMac
import org.bouncycastle.crypto.params.KeyParameter

internal object NoiseKeyDerivation {
    fun derive(
        chainingKey: ByteArray,
        inputKeyMaterial: ByteArray,
    ): DerivedKeys {
        val pseudorandomKey = ByteArray(KEY_LENGTH_BYTES)
        try {
            authenticate(chainingKey, pseudorandomKey, inputKeyMaterial)
            val keys = DerivedKeys(ByteArray(KEY_LENGTH_BYTES), ByteArray(KEY_LENGTH_BYTES))
            return wipedOnFailure(keys::wipe) {
                authenticate(pseudorandomKey, keys.first, byteArrayOf(1))
                authenticate(pseudorandomKey, keys.second, keys.first, byteArrayOf(2))
                keys
            }
        } finally {
            pseudorandomKey.fill(0)
        }
    }

    private fun authenticate(
        key: ByteArray,
        code: ByteArray,
        vararg inputs: ByteArray,
    ) {
        val keyParameter = KeyParameter(key)
        val authenticator = HMac(SHA256Digest())
        try {
            authenticator.init(keyParameter)
        } finally {
            keyParameter.key.fill(0)
        }
        inputs.forEach { input -> authenticator.update(input, 0, input.size) }
        authenticator.doFinal(code, 0)
    }
}
