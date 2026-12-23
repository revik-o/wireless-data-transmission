package com.revik.wdt.protocol.identity

@JvmInline
value class TransferIdentifier private constructor(
    val text: String,
) {
    companion object {
        private val uuidVersion4Pattern =
            Regex("[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")

        fun parse(text: String): TransferIdentifier? =
            if (uuidVersion4Pattern.matches(text)) TransferIdentifier(text) else null
    }
}
