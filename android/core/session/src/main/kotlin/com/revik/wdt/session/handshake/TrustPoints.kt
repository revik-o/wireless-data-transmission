package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.session.SessionFailure

fun interface InitiatorTrustPoint {
    fun refusalOf(remoteFingerprint: DeviceFingerprint): SessionFailure?
}

fun interface ResponderTrustPoint {
    fun refusalOf(
        remoteFingerprint: DeviceFingerprint,
        connectionIntent: ConnectionIntent,
    ): ErrorCode?
}
