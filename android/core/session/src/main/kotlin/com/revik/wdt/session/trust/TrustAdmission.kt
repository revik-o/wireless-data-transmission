package com.revik.wdt.session.trust

import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.identity.PairingToken

class TrustAdmission private constructor(
    val scope: SessionScope,
    val admittedStanding: PeerStanding,
    val admittedPairingToken: PairingToken?,
    val identityGeneration: Long,
    val revocationCount: Long,
) {
    internal fun isRemovedIn(
        trustView: LocalTrustView,
        remoteFingerprint: DeviceFingerprint,
    ): Boolean =
        trustView.identityGeneration != identityGeneration ||
            trustView.revocationCount(remoteFingerprint) != revocationCount ||
            trustView.standingOf(remoteFingerprint) < admittedStanding

    class Builder {
        private var scope: SessionScope? = null
        private var admittedStanding: PeerStanding? = null
        private var admittedPairingToken: PairingToken? = null
        private var identityGeneration: Long? = null
        private var revocationCount: Long? = null

        fun scope(scope: SessionScope) = apply { this.scope = scope }

        fun admittedStanding(admittedStanding: PeerStanding) = apply { this.admittedStanding = admittedStanding }

        fun admittedPairingToken(admittedPairingToken: PairingToken?) =
            apply { this.admittedPairingToken = admittedPairingToken }

        fun identityGeneration(identityGeneration: Long) = apply { this.identityGeneration = identityGeneration }

        fun revocationCount(revocationCount: Long) = apply { this.revocationCount = revocationCount }

        fun build() =
            TrustAdmission(
                scope = requireNotNull(scope) { "scope is required" },
                admittedStanding = requireNotNull(admittedStanding) { "admittedStanding is required" },
                admittedPairingToken = admittedPairingToken,
                identityGeneration = requireNotNull(identityGeneration) { "identityGeneration is required" },
                revocationCount = requireNotNull(revocationCount) { "revocationCount is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
