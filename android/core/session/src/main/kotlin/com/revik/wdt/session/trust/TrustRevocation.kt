package com.revik.wdt.session.trust

import com.revik.wdt.protocol.identity.DeviceFingerprint

data class TrustRevocation(
    val revokedTrust: RevokedTrust,
)

sealed interface RevokedTrust {
    data class OfDevice(
        val fingerprint: DeviceFingerprint,
    ) : RevokedTrust

    data object OfEveryDevice : RevokedTrust
}
