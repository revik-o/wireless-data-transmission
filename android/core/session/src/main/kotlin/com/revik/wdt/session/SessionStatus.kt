package com.revik.wdt.session

import com.revik.wdt.protocol.ProtocolVersion

sealed interface SessionStatus {
    data object Idle : SessionStatus

    data class Connecting(
        val peerName: String,
    ) : SessionStatus

    data class Established(
        val peerName: String,
        val protocolVersion: ProtocolVersion,
    ) : SessionStatus
}
