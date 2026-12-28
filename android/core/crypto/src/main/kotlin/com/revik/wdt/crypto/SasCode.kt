package com.revik.wdt.crypto

private const val CONTEXT_LABEL = "WDT SAS v2"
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

    internal companion object {
        fun derive(
            handshakeHash: ByteArray,
            responderNonce: ByteArray,
            initiatorNonce: ByteArray,
        ): SasCode {
            val leadingNumber =
                deriveBytes(handshakeHash, responderNonce, initiatorNonce).wipedAfter { sasBytes ->
                    sasBytes.take(NUMBER_LENGTH_BYTES).fold(0L) { accumulated, byte ->
                        (accumulated shl Byte.SIZE_BITS) or byte.toUByte().toLong()
                    }
                }
            return SasCode((leadingNumber % MODULUS).toInt())
        }

        fun deriveBytes(
            handshakeHash: ByteArray,
            responderNonce: ByteArray,
            initiatorNonce: ByteArray,
        ): ByteArray {
            val inputKeyMaterial = ByteArray(3 * KEY_LENGTH_BYTES)
            handshakeHash.copyInto(inputKeyMaterial)
            responderNonce.copyInto(inputKeyMaterial, KEY_LENGTH_BYTES)
            initiatorNonce.copyInto(inputKeyMaterial, 2 * KEY_LENGTH_BYTES)
            return inputKeyMaterial.wipedAfter { keyMaterial ->
                HkdfSha256.derive(
                    inputKeyMaterial = keyMaterial,
                    salt = ByteArray(KEY_LENGTH_BYTES),
                    contextLabel = CONTEXT_LABEL.encodeToByteArray(),
                    outputLength = OUTPUT_LENGTH_BYTES,
                )
            }
        }
    }
}
