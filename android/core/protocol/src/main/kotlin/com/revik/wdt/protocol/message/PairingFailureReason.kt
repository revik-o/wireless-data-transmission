package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.WireNamed

enum class PairingFailureReason(
    override val wireName: String,
) : WireNamed {
    BUSY("busy"),
    PAIRING_REJECTED("pairingRejected"),
    SAS_MISMATCH("sasMismatch"),
    CANCELLED("cancelled"),
    PAIRING_TIMED_OUT("pairingTimedOut"),
}
