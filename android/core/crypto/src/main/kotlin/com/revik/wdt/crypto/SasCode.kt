package com.revik.wdt.crypto

private const val CONTEXT_LABEL = "WDT SAS v1"
private const val OUTPUT_LENGTH_BYTES = 8
private const val NUMBER_LENGTH_BYTES = 4
private const val MODULUS = 1_000_000L
private const val DIGIT_COUNT = 6
private const val GROUP_LENGTH = 3

class SasCode private constructor(
    val number: Int,
) {
    val digits: String get() = number.toString().padStart(DIGIT_COUNT, '0')

    val displayWithSpace: String get() = digits.chunked(GROUP_LENGTH).joinToString(" ")

    val displayWithHyphen: String get() = digits.chunked(GROUP_LENGTH).joinToString("-")

    companion object {
        internal fun fromHandshakeHash(handshakeHash: ByteArray): SasCode {
            require(handshakeHash.size == KEY_LENGTH_BYTES) { "a handshake hash has $KEY_LENGTH_BYTES bytes" }
            val sasBytes =
                HkdfSha256.derive(
                    inputKeyMaterial = handshakeHash,
                    salt = ByteArray(KEY_LENGTH_BYTES),
                    contextLabel = CONTEXT_LABEL.encodeToByteArray(),
                    outputLength = OUTPUT_LENGTH_BYTES,
                )
            val leadingNumber =
                sasBytes.take(NUMBER_LENGTH_BYTES).fold(0L) { accumulated, byte ->
                    (accumulated shl Byte.SIZE_BITS) or byte.toUByte().toLong()
                }
            return SasCode((leadingNumber % MODULUS).toInt())
        }
    }
}
