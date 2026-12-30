package com.revik.wdt.session

import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.protocol.error.ProtocolFailure

internal fun sessionFailureOf(cryptoFailure: CryptoFailure): SessionFailure {
    if (cryptoFailure == CryptoFailure.TRANSPORT_DECRYPTION_FAILED) {
        return SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION)
    }
    val kind = HandshakeFailureKind.entries.firstOrNull { kind -> kind.wireName == cryptoFailure.wireName }
    return if (kind == null) SessionFailure.Cryptography(cryptoFailure) else SessionFailure.Handshake(kind)
}

internal fun sessionFailureOf(protocolFailure: ProtocolFailure): SessionFailure =
    when (protocolFailure) {
        ProtocolFailure.HANDSHAKE_PAYLOAD_INVALID -> SessionFailure.Handshake(HandshakeFailureKind.PAYLOAD_INVALID)
        ProtocolFailure.HANDSHAKE_MESSAGE_LENGTH -> SessionFailure.Handshake(HandshakeFailureKind.MESSAGE_LENGTH)
        ProtocolFailure.PROTOCOL_VIOLATION -> SessionFailure.Protocol(protocolFailure)
        ProtocolFailure.MALFORMED_MESSAGE -> SessionFailure.Protocol(protocolFailure)
    }
