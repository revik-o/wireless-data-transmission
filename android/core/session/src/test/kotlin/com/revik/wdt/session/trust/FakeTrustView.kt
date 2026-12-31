package com.revik.wdt.session.trust

import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.eventstream.EventStream
import com.revik.wdt.eventstream.EventStreamOutcome
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.network.DeviceVisibility
import kotlinx.coroutines.flow.Flow

internal class FakeTrustView(
    initialKeyPair: StaticKeyPair,
) : LocalTrustView {
    var onKeyPairCopied: () -> Unit = {}
    var onIdentityGenerationRead: () -> Unit = {}
    var ownKeyPair = initialKeyPair.copy()
    val handedOutKeyPairs = mutableListOf<StaticKeyPair>()

    override fun copyStaticKeyPair(): StaticKeyPair {
        val copy = ownKeyPair.copy()
        handedOutKeyPairs.add(copy)
        onKeyPairCopied()
        return copy
    }

    override var visibility = DeviceVisibility.EVERYONE
    override var isPairingScreenOpen = false
    override var validPairingToken: PairingToken? = null
        get() = field.takeIf { isPairingScreenOpen }
    override var identityGeneration = 0L
        get() {
            onIdentityGenerationRead()
            return field
        }
    val standings = mutableMapOf<DeviceFingerprint, PeerStanding>()
    val acceptedTransfers = mutableMapOf<DeviceFingerprint, Set<TransferIdentifier>>()
    private val revocationCounts = mutableMapOf<DeviceFingerprint, Long>()
    var onStandingOf: (DeviceFingerprint) -> Unit = {}
    private val revocationStream = EventStream<TrustRevocation>()
    var isLosingNotices = false
    var onSubscribe: () -> Flow<EventStreamOutcome<TrustRevocation>> = { revocationStream.subscribe() }

    override fun subscribeRevocations(): Flow<EventStreamOutcome<TrustRevocation>> = onSubscribe()

    private fun publish(revokedTrust: RevokedTrust) {
        if (!isLosingNotices) revocationStream.publish(TrustRevocation(revokedTrust))
    }

    override fun standingOf(fingerprint: DeviceFingerprint): PeerStanding {
        val standing = standings[fingerprint] ?: PeerStanding.UNKNOWN
        onStandingOf(fingerprint)
        return standing
    }

    override fun acceptedUnfinishedTransfers(fingerprint: DeviceFingerprint): Set<TransferIdentifier> =
        acceptedTransfers[fingerprint].orEmpty()

    override fun revocationCount(fingerprint: DeviceFingerprint): Long = revocationCounts[fingerprint] ?: 0L

    fun revoke(fingerprint: DeviceFingerprint) {
        revocationCounts[fingerprint] = revocationCount(fingerprint) + 1
        standings.remove(fingerprint)
        acceptedTransfers.remove(fingerprint)
        publish(RevokedTrust.OfDevice(fingerprint))
    }

    fun resetIdentity() {
        (standings.keys + acceptedTransfers.keys).toList().forEach(::revoke)
        ownKeyPair.close()
        ownKeyPair = StaticKeyPair.generate()
        validPairingToken = null
        identityGeneration++
        publish(RevokedTrust.OfEveryDevice)
    }
}
