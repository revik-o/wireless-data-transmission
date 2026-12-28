package com.revik.wdt.crypto

class SasOpening internal constructor(
    private val nonceBytes: ByteArray,
    val code: SasCode,
) {
    val responderNonce: ByteArray get() = nonceBytes.copyOf()
}
