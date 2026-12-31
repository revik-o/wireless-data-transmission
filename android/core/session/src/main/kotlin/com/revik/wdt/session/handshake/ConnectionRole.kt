package com.revik.wdt.session.handshake

import com.revik.wdt.session.trust.PeerStanding
import com.revik.wdt.session.trust.TrustAdmission

enum class ConnectionRole {
    INITIATOR,
    RESPONDER,
    ;

    internal fun isFacingAStranger(admission: TrustAdmission): Boolean =
        this == RESPONDER && admission.admittedStanding == PeerStanding.UNKNOWN
}
