package com.revik.wdt.protocol.identity

private const val SHORT_FORM_BYTES = 8
private const val CHARACTERS_PER_BYTE = 2

@JvmInline
value class DeviceFingerprint private constructor(
    val text: String,
) {
    val shortDisplayForm: String
        get() =
            text
                .take(SHORT_FORM_BYTES * CHARACTERS_PER_BYTE)
                .chunked(CHARACTERS_PER_BYTE)
                .joinToString(":")
                .uppercase()

    companion object {
        private val fingerprintPattern = Regex("[0-9a-f]{64}")

        fun parse(text: String): DeviceFingerprint? =
            if (fingerprintPattern.matches(text)) DeviceFingerprint(text) else null
    }
}
