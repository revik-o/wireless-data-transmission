package com.revik.wdt.crypto

import com.revik.wdt.protocol.ProtocolLimits

private const val MINIMUM_CONNECTION_INTENT_BYTES = 1

enum class HandshakeMessage(
    val lengthBytes: IntRange,
    internal val payloadLengthBytes: IntRange,
    internal val tokens: List<HandshakeToken>,
) {
    FIRST(
        ProtocolLimits.FIRST_HANDSHAKE_MESSAGE_BYTES..ProtocolLimits.FIRST_HANDSHAKE_MESSAGE_BYTES,
        0..0,
        listOf(HandshakeToken.EPHEMERAL),
    ),
    SECOND(
        ProtocolLimits.SECOND_HANDSHAKE_MESSAGE_BYTES..ProtocolLimits.SECOND_HANDSHAKE_MESSAGE_BYTES,
        0..0,
        listOf(
            HandshakeToken.EPHEMERAL,
            HandshakeToken.EPHEMERAL_EPHEMERAL,
            HandshakeToken.STATIC,
            HandshakeToken.EPHEMERAL_STATIC,
        ),
    ),
    THIRD(
        ProtocolLimits.MINIMUM_THIRD_HANDSHAKE_MESSAGE_BYTES..ProtocolLimits.MAXIMUM_THIRD_HANDSHAKE_MESSAGE_BYTES,
        MINIMUM_CONNECTION_INTENT_BYTES..ProtocolLimits.MAXIMUM_CONNECTION_INTENT_BYTES,
        listOf(HandshakeToken.STATIC, HandshakeToken.STATIC_EPHEMERAL),
    ),
}
