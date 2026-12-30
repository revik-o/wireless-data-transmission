package com.revik.wdt.session.trust

import com.revik.wdt.protocol.identity.DeviceFingerprint

class TrustObservation private constructor(
    internal val trustView: LocalTrustView,
    internal val expectedPeer: ExpectedPeer,
    internal val identityGeneration: Long,
    private val expectedRevocationCount: Long?,
) {
    internal fun revocationCountOf(remoteFingerprint: DeviceFingerprint): Long =
        expectedRevocationCount ?: trustView.revocationCount(remoteFingerprint)

    internal fun isHitByChange(
        remoteFingerprint: DeviceFingerprint,
        revocationCount: Long,
    ): Boolean =
        trustView.identityGeneration != identityGeneration ||
            trustView.revocationCount(remoteFingerprint) != revocationCount

    internal fun isRemovedSince(
        remoteFingerprint: DeviceFingerprint,
        admission: TrustAdmission,
    ): Boolean =
        isHitByChange(remoteFingerprint, admission.revocationCount) ||
            trustView.standingOf(remoteFingerprint) < admission.admittedStanding

    companion object {
        fun startingNow(
            trustView: LocalTrustView,
            expectedPeer: ExpectedPeer,
        ): TrustObservation =
            TrustObservation(
                trustView = trustView,
                expectedPeer = expectedPeer,
                identityGeneration = trustView.identityGeneration,
                expectedRevocationCount =
                    (expectedPeer as? ExpectedPeer.Fingerprint)?.let { expected ->
                        trustView.revocationCount(expected.fingerprint)
                    },
            )
    }
}
