package com.revik.wdt.session

import dev.zacsweers.metro.Inject

@Inject
class SessionStatusDescriber {
    fun describe(sessionStatus: SessionStatus): String =
        when (sessionStatus) {
            SessionStatus.Idle -> {
                "Session idle"
            }

            is SessionStatus.Connecting -> {
                "Connecting to ${sessionStatus.peerName}"
            }

            is SessionStatus.Established -> {
                "Connected to ${sessionStatus.peerName} with protocol ${sessionStatus.protocolVersion.number}"
            }
        }

    fun describeAll(sessionStatuses: List<SessionStatus>): String =
        sessionStatuses.joinToString(separator = "; ") { sessionStatus -> describe(sessionStatus) }
}
