package com.revik.wdt.session.trust

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.network.DeviceVisibility

internal class ResponderTrustCheck(
    private val observation: TrustObservation,
) {
    private val trustView = observation.trustView

    fun decide(
        remoteFingerprint: DeviceFingerprint,
        ownFingerprint: DeviceFingerprint,
        connectionIntent: ConnectionIntent,
    ): TrustDecision =
        if (remoteFingerprint == ownFingerprint) {
            TrustDecision.Refused(ErrorCode.UNTRUSTED_PEER, isStranger = true)
        } else {
            decideByTrust(remoteFingerprint, connectionIntent)
        }

    private fun decideByTrust(
        remoteFingerprint: DeviceFingerprint,
        connectionIntent: ConnectionIntent,
    ): TrustDecision {
        val revocationCount = observation.revocationCountOf(remoteFingerprint)
        val standing = trustView.standingOf(remoteFingerprint)
        val isUnknown = standing == PeerStanding.UNKNOWN
        val scope = scopeOf(standing, remoteFingerprint, connectionIntent)
        val admittedToken = scope?.let { admittedScope -> admittedToken(admittedScope, connectionIntent) }
        return when {
            observation.isHitByChange(remoteFingerprint, revocationCount) -> {
                TrustDecision.Refused(ErrorCode.UNTRUSTED_PEER, isUnknown)
            }

            scope == null -> {
                TrustDecision.Refused(refusalCode(isUnknown, connectionIntent), isUnknown)
            }

            else -> {
                TrustDecision.Admitted(
                    TrustAdmission
                        .builder()
                        .scope(scope)
                        .admittedStanding(standing)
                        .admittedPairingToken(admittedToken)
                        .identityGeneration(observation.identityGeneration)
                        .revocationCount(revocationCount)
                        .build(),
                )
            }
        }
    }

    private fun scopeOf(
        standing: PeerStanding,
        remoteFingerprint: DeviceFingerprint,
        connectionIntent: ConnectionIntent,
    ): SessionScope? =
        when (connectionIntent) {
            is ConnectionIntent.Control -> {
                if (standing == PeerStanding.UNKNOWN) unknownScope(remoteFingerprint) else SessionScope.FULL_TRUST
            }

            is ConnectionIntent.TransferData -> {
                SessionScope.FULL_TRUST.takeIf { scope ->
                    standing != PeerStanding.UNKNOWN &&
                        connectionIntent.transferIdentifier in
                        trustView.acceptedUnfinishedTransfers(remoteFingerprint)
                }
            }

            ConnectionIntent.Presence -> {
                SessionScope.FULL_TRUST.takeIf { scope -> standing == PeerStanding.TRUSTED_BY_PAIRING }
            }
        }

    private fun unknownScope(remoteFingerprint: DeviceFingerprint): SessionScope? =
        when {
            trustView.visibility == DeviceVisibility.EVERYONE -> {
                SessionScope.UNKNOWN_VISIBLE_TO_EVERYONE
            }

            trustView.isPairingScreenOpen -> {
                SessionScope.UNKNOWN_PAIRING_SCREEN_OPEN
            }

            trustView.acceptedUnfinishedTransfers(remoteFingerprint).isNotEmpty() -> {
                SessionScope.UNKNOWN_WITH_ACCEPTED_TRANSFER
            }

            else -> {
                null
            }
        }

    private fun admittedToken(
        scope: SessionScope,
        connectionIntent: ConnectionIntent,
    ): PairingToken? {
        if (scope == SessionScope.FULL_TRUST) return null
        val token = (connectionIntent as? ConnectionIntent.Control)?.pairingToken
        return token?.takeIf { offered -> offered == trustView.validPairingToken }
    }

    private fun refusalCode(
        isUnknown: Boolean,
        connectionIntent: ConnectionIntent,
    ): ErrorCode =
        if (!isUnknown && connectionIntent is ConnectionIntent.TransferData) {
            ErrorCode.TRANSFER_NOT_FOUND
        } else {
            ErrorCode.UNTRUSTED_PEER
        }
}
