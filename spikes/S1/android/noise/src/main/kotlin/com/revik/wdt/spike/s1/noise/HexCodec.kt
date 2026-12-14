package com.revik.wdt.spike.s1.noise

object HexCodec {
    private const val DIGITS = "0123456789abcdef"
    private const val BITS_PER_DIGIT = 4
    private const val LOW_DIGIT_MASK = 0x0f
    private const val BYTE_MASK = 0xff
    private const val DIGITS_PER_BYTE = 2

    fun encode(bytes: ByteArray): String {
        val builder = StringBuilder(bytes.size * DIGITS_PER_BYTE)
        bytes.forEach { byteValue ->
            val unsignedValue = byteValue.toInt() and BYTE_MASK
            builder.append(DIGITS[unsignedValue shr BITS_PER_DIGIT])
            builder.append(DIGITS[unsignedValue and LOW_DIGIT_MASK])
        }
        return builder.toString()
    }

    fun decode(text: String): ByteArray {
        require(text.length % DIGITS_PER_BYTE == 0) { "hexadecimal text must have an even length" }
        return ByteArray(text.length / DIGITS_PER_BYTE) { byteIndex ->
            val highDigit = digitValue(text[byteIndex * DIGITS_PER_BYTE])
            val lowDigit = digitValue(text[byteIndex * DIGITS_PER_BYTE + 1])
            ((highDigit shl BITS_PER_DIGIT) or lowDigit).toByte()
        }
    }

    private fun digitValue(digit: Char): Int {
        val value = DIGITS.indexOf(digit.lowercaseChar())
        require(value >= 0) { "not a hexadecimal digit: $digit" }
        return value
    }
}
