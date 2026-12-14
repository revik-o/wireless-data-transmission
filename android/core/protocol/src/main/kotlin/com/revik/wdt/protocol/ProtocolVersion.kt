package com.revik.wdt.protocol

@JvmInline
value class ProtocolVersion(
    val number: Int,
) {
    companion object {
        val current = ProtocolVersion(number = 1)
    }
}
