package com.revik.wdt.protocol.identity

@JvmInline
value class DeviceFingerprint private constructor(
    val text: String,
) {
    companion object {
        private val fingerprintPattern = Regex("[0-9a-f]{64}")

        fun parse(text: String): DeviceFingerprint? =
            if (fingerprintPattern.matches(text)) DeviceFingerprint(text) else null
    }
}
