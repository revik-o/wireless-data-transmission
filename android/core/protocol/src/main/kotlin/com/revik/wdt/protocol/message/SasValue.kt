package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.toLowercaseHexadecimal

private const val VALUE_LENGTH_BYTES = 32
private const val HEXADECIMAL_RADIX = 16
private const val DIGITS_PER_BYTE = 2

class SasValue private constructor(
    val text: String,
) {
    val bytes: ByteArray
        get() =
            text
                .chunked(DIGITS_PER_BYTE)
                .map { digits -> digits.toInt(HEXADECIMAL_RADIX).toByte() }
                .toByteArray()

    override fun equals(other: Any?): Boolean = other is SasValue && other.text == text

    override fun hashCode(): Int = text.hashCode()

    override fun toString(): String = "SasValue(redacted)"

    companion object {
        private val valuePattern = Regex("[0-9a-f]{64}")

        fun parse(text: String): SasValue? = if (valuePattern.matches(text)) SasValue(text) else null

        fun fromBytes(bytes: ByteArray): SasValue {
            require(bytes.size == VALUE_LENGTH_BYTES) { "a value of the code exchange has $VALUE_LENGTH_BYTES bytes" }
            return SasValue(bytes.toLowercaseHexadecimal())
        }
    }
}
