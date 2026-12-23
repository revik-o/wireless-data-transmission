package com.revik.wdt.protocol.error

enum class ProtocolFailure(
    val wireName: String,
) {
    PROTOCOL_VIOLATION("protocolViolation"),
    HANDSHAKE_PAYLOAD_INVALID("handshakePayloadInvalid"),
    HANDSHAKE_MESSAGE_LENGTH("handshakeMessageLength"),
}
