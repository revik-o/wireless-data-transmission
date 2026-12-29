package com.revik.wdt.session

import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolFailure
import java.io.IOException

sealed interface SessionFailure {
    data class Handshake(
        val kind: HandshakeFailureKind,
    ) : SessionFailure

    data object VersionUnsupported : SessionFailure

    data object PeerBusy : SessionFailure

    data class RefusedLocally(
        val errorCode: ErrorCode,
    ) : SessionFailure

    data class RefusedByPeer(
        val errorCode: ErrorCode,
    ) : SessionFailure

    data object ClosedLocally : SessionFailure

    data object PeerClosed : SessionFailure

    data class ConnectionFailed(
        val cause: IOException,
    ) : SessionFailure {
        override fun toString(): String = "ConnectionFailed(cause=${cause.javaClass.simpleName})"
    }

    data class Cryptography(
        val cryptoFailure: CryptoFailure,
    ) : SessionFailure

    data class Protocol(
        val protocolFailure: ProtocolFailure,
    ) : SessionFailure
}

class SessionException(
    val failure: SessionFailure,
    cause: Throwable? = null,
) : Exception(failure.toString(), cause)

internal fun sessionFailureOf(cryptoFailure: CryptoFailure): SessionFailure {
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
