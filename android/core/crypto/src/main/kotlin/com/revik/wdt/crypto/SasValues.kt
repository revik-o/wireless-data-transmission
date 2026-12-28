package com.revik.wdt.crypto

import java.security.SecureRandom

internal fun sasValueCopy(value: ByteArray): ByteArray {
    if (value.size != KEY_LENGTH_BYTES) throw CryptoException(CryptoFailure.SAS_VALUE_LENGTH)
    return value.copyOf()
}

internal fun <R> ByteArray.wipedAfter(operation: (ByteArray) -> R): R =
    try {
        operation(this)
    } finally {
        fill(0)
    }

internal fun SecureRandom.drawSasNonce(): ByteArray {
    val nonce = ByteArray(KEY_LENGTH_BYTES)
    runCatching { nextBytes(nonce) }.onFailure {
        nonce.fill(0)
        throw CryptoException(CryptoFailure.RANDOM_GENERATOR_FAILED)
    }
    return nonce
}
