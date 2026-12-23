package com.revik.wdt.conformance.suites

private const val HEXADECIMAL_RADIX = 16

internal fun hexadecimalBytes(text: String): ByteArray =
    text.chunked(2).map { pair -> pair.toInt(HEXADECIMAL_RADIX).toByte() }.toByteArray()
