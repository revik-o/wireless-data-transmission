package com.revik.wdt.crypto

private const val PREFIX = "WDT/2 prologue"
private const val PREAMBLE_LENGTH_BYTES = 8

class HandshakePrologue private constructor(
    internal val bytes: ByteArray,
) {
    companion object {
        fun compose(
            initiatorPreamble: ByteArray,
            responderPreamble: ByteArray,
        ): HandshakePrologue {
            require(initiatorPreamble.size == PREAMBLE_LENGTH_BYTES) { "a preamble has $PREAMBLE_LENGTH_BYTES bytes" }
            require(responderPreamble.size == PREAMBLE_LENGTH_BYTES) { "a preamble has $PREAMBLE_LENGTH_BYTES bytes" }
            return HandshakePrologue(PREFIX.encodeToByteArray() + initiatorPreamble + responderPreamble)
        }
    }
}
