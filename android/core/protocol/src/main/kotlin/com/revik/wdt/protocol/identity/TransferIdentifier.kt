package com.revik.wdt.protocol.identity

@JvmInline
value class TransferIdentifier private constructor(
    val text: String,
) {
    companion object {
        fun parse(text: String): TransferIdentifier? = UniqueIdentifier.parse(text)?.let { TransferIdentifier(text) }
    }
}
