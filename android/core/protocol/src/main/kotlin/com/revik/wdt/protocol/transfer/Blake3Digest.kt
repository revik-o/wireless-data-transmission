package com.revik.wdt.protocol.transfer

@JvmInline
value class Blake3Digest private constructor(
    val text: String,
) {
    override fun toString(): String = "Blake3Digest"

    companion object {
        private val digestPattern = Regex("[0-9a-f]{64}")

        fun parse(text: String): Blake3Digest? = if (digestPattern.matches(text)) Blake3Digest(text) else null
    }
}
