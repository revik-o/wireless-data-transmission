package com.revik.wdt.session.trust

import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure

internal class InitiatorTrustCheck(
    private val observation: TrustObservation,
) {
    fun admissionOf(
        remoteFingerprint: DeviceFingerprint,
        ownFingerprint: DeviceFingerprint,
        connectionIntent: ConnectionIntent,
    ): TrustAdmission? {
        requireExpectedKey(remoteFingerprint, ownFingerprint)
        val revocationCount = observation.revocationCountOf(remoteFingerprint)
        val standing = observation.trustView.standingOf(remoteFingerprint)
        val isUnpairedPresence =
            connectionIntent == ConnectionIntent.Presence && standing != PeerStanding.TRUSTED_BY_PAIRING
        if (isUnpairedPresence || observation.isHitByChange(remoteFingerprint, revocationCount)) return null
        val isUnverified = observation.expectedPeer == ExpectedPeer.Unverified
        return TrustAdmission
            .builder()
            .scope(if (isUnverified) SessionScope.INITIATED_UNVERIFIED_FOR_PAIRING_ONLY else SessionScope.INITIATED)
            .admittedStanding(standing)
            .identityGeneration(observation.identityGeneration)
            .revocationCount(revocationCount)
            .build()
    }

    private fun requireExpectedKey(
        remoteFingerprint: DeviceFingerprint,
        ownFingerprint: DeviceFingerprint,
    ) {
        val expected = observation.expectedPeer as? ExpectedPeer.Fingerprint
        val isWrongKey = expected != null && expected.fingerprint != remoteFingerprint
        if (remoteFingerprint == ownFingerprint || isWrongKey) {
            throw SessionException(SessionFailure.Handshake(HandshakeFailureKind.REMOTE_KEY_MISMATCH))
        }
    }
}
