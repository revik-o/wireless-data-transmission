package com.revik.wdt.session.trust

import com.revik.wdt.protocol.identity.DeviceFingerprint

sealed interface ExpectedPeer {
    data class Fingerprint(
        val fingerprint: DeviceFingerprint,
    ) : ExpectedPeer

    data object Unverified : ExpectedPeer
}
