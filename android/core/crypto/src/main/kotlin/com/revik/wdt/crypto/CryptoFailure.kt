package com.revik.wdt.crypto

import com.revik.wdt.protocol.error.ProtocolFailure

enum class CryptoFailure(
    val wireName: String?,
) {
    NON_CANONICAL_KEY("nonCanonicalKey"),
    LOW_ORDER_KEY("lowOrderKey"),
    HANDSHAKE_MESSAGE_LENGTH(ProtocolFailure.HANDSHAKE_MESSAGE_LENGTH.wireName),
    HANDSHAKE_DECRYPTION_FAILED("handshakeDecryptionFailed"),
    HANDSHAKE_OUT_OF_ORDER(null),
    KEY_PAIR_CLOSED(null),
    CLOSED(null),
}
