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
    SAS_STEP_ALREADY_USED(null),
    SAS_VALUE_LENGTH(null),
    SAS_COMMITMENT_MISMATCH(null),
    RANDOM_GENERATOR_FAILED(null),
    PLAINTEXT_LENGTH(null),
    TRANSPORT_DECRYPTION_FAILED(null),
    TRANSPORT_CIPHER_DISABLED(null),
    NONCE_EXHAUSTED("nonceExhausted"),
    TRANSPORT_KEYS_ALREADY_TAKEN(null),
    ZERO_PRIVATE_KEY(null),
}
