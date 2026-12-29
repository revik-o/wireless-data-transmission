package com.revik.wdt.session

import com.revik.wdt.protocol.WireNamed
import com.revik.wdt.protocol.error.ProtocolFailure

enum class HandshakeFailureKind(
    override val wireName: String,
) : WireNamed {
    PREAMBLE_INVALID("preambleInvalid"),
    MESSAGE_LENGTH(ProtocolFailure.HANDSHAKE_MESSAGE_LENGTH.wireName),
    DEADLINE("handshakeDeadline"),
    NON_CANONICAL_KEY("nonCanonicalKey"),
    LOW_ORDER_KEY("lowOrderKey"),
    DECRYPTION_FAILED("handshakeDecryptionFailed"),
    PAYLOAD_INVALID(ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID.wireName),
    REMOTE_KEY_MISMATCH("remoteKeyMismatch"),
}
