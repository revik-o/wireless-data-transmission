package com.revik.wdt.crypto

import org.bouncycastle.crypto.modes.AEADCipher
import org.bouncycastle.crypto.params.AEADParameters
import org.bouncycastle.crypto.params.KeyParameter

private const val NONCE_LENGTH_BYTES = 12
private const val NONCE_COUNTER_OFFSET = 4
private const val TAG_LENGTH_BITS = 128

internal fun chaChaPolyNonce(counter: ULong): ByteArray =
    ByteArray(NONCE_LENGTH_BYTES) { index ->
        if (index < NONCE_COUNTER_OFFSET) {
            0
        } else {
            (counter shr ((index - NONCE_COUNTER_OFFSET) * Byte.SIZE_BITS)).toByte()
        }
    }

internal fun <R> AEADCipher.processingWith(
    isEncrypting: Boolean,
    key: ByteArray,
    counter: ULong,
    associatedData: ByteArray,
    operation: (AEADCipher) -> R,
): R {
    val keyParameter = KeyParameter(key)
    try {
        init(isEncrypting, AEADParameters(keyParameter, TAG_LENGTH_BITS, chaChaPolyNonce(counter), associatedData))
        return operation(this)
    } finally {
        keyParameter.key.fill(0)
    }
}
