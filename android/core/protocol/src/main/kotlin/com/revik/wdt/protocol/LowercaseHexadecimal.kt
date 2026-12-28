package com.revik.wdt.protocol

private const val HEXADECIMAL_RADIX = 16
private const val DIGITS_PER_BYTE = 2

fun ByteArray.toLowercaseHexadecimal(): String =
    joinToString("") { byte -> byte.toUByte().toString(HEXADECIMAL_RADIX).padStart(DIGITS_PER_BYTE, '0') }
