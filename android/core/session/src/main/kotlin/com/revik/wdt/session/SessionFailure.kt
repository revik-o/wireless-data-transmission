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

    data object SilenceTimeout : SessionFailure

    data object WriteStall : SessionFailure

    data object BindingDeadlineMissed : SessionFailure

    data class Unexpected(
        val cause: Throwable,
    ) : SessionFailure {
        override fun toString(): String = "Unexpected(cause=${cause.javaClass.simpleName})"
    }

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
