package com.revik.wdt.session.trust

import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.eventstream.EventStreamOutcome
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.network.DeviceVisibility
import kotlinx.coroutines.flow.Flow

interface LocalTrustView {
    val visibility: DeviceVisibility
    val isPairingScreenOpen: Boolean
    val validPairingToken: PairingToken?
    val identityGeneration: Long

    fun copyStaticKeyPair(): StaticKeyPair

    fun standingOf(fingerprint: DeviceFingerprint): PeerStanding

    fun acceptedUnfinishedTransfers(fingerprint: DeviceFingerprint): Set<TransferIdentifier>

    fun revocationCount(fingerprint: DeviceFingerprint): Long

    fun subscribeRevocations(): Flow<EventStreamOutcome<TrustRevocation>>
}
