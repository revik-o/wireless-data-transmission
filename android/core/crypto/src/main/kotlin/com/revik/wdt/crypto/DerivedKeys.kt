package com.revik.wdt.crypto

internal class DerivedKeys(
    val first: ByteArray,
    val second: ByteArray,
) {
    fun wipe() {
        first.fill(0)
        second.fill(0)
    }
}
