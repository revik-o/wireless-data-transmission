package com.revik.wdt.crypto

import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.toLowercaseHexadecimal
import org.bouncycastle.crypto.digests.SHA256Digest

private const val SHORT_FORM_BYTES = 8
private const val CHARACTERS_PER_BYTE = 2

object PublicKeyFingerprint {
    fun of(publicKey: ByteArray): DeviceFingerprint {
        require(publicKey.size == KEY_LENGTH_BYTES) { "a public key has $KEY_LENGTH_BYTES bytes" }
        val digest = SHA256Digest()
        digest.update(publicKey, 0, publicKey.size)
        val hash = ByteArray(digest.digestSize)
        digest.doFinal(hash, 0)
        return requireNotNull(DeviceFingerprint.parse(hash.toLowercaseHexadecimal()))
    }
}

val DeviceFingerprint.shortDisplayForm: String
    get() =
        text
            .take(SHORT_FORM_BYTES * CHARACTERS_PER_BYTE)
            .chunked(CHARACTERS_PER_BYTE)
            .joinToString(":")
            .uppercase()
