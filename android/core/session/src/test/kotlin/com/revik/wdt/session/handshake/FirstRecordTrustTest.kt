package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.TransportCiphers
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.PeerStanding
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlin.test.assertTrue

private enum class Change { RESET, REMOVAL, REMOVED_AND_TRUSTED_AGAIN, LOWERED_TRUST }

class FirstRecordTrustTest : PipeGuardedTest() {
    private val remote = peerKeyPair.fingerprint
    private val untrusted = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)
    private val roles = listOf(false, true)

    @Test
    fun `trust that changes before the deviceHello is sent stops the sending`() {
        roles.forEach { isDeviceResponder ->
            Change.entries.forEach { change -> assertStoppedBeforeSending(isDeviceResponder, change) }
        }
        assertStoppedBeforeSending(true, Change.RESET, PeerStanding.UNKNOWN)
    }

    @Test
    fun `trust that changes while the peer's deviceHello is awaited ends the session with an error`() {
        roles.forEach { isDeviceResponder ->
            Change.entries.forEach { change ->
                assertStoppedBeforeReturn(isDeviceResponder, change, PeerStanding.TRUSTED_BY_PAIRING)
            }
            assertStoppedBeforeReturn(isDeviceResponder, Change.RESET, PeerStanding.UNKNOWN)
            val otherVersion = helloOf("Peer", protocolVersion = 2)
            assertStoppedBeforeReturn(isDeviceResponder, Change.REMOVAL, PeerStanding.TRUSTED_BY_PAIRING, otherVersion)
        }
    }

    @Test
    fun `trust that grows while the peer's deviceHello is awaited changes nothing`() {
        roles.forEach { isDeviceResponder ->
            val rig = Rig(isDeviceResponder)
            val outcome = rig.start()
            rig.deliver(rig.turns())
            rig.peer.awaitOtherSideWaiting()

            rig.trustView.standings[remote] = PeerStanding.TRUSTED_BY_PAIRING
            rig.deliver(listOf(rig.firstRecordTurn()))

            assertEquals(PeerStanding.UNKNOWN, outcome.completed().admission.admittedStanding)
        }
    }

    private fun assertStoppedBeforeSending(
        isDeviceResponder: Boolean,
        change: Change,
        standing: PeerStanding = PeerStanding.TRUSTED_BY_PAIRING,
    ) {
        val rig = trusting(isDeviceResponder, standing)
        if (isDeviceResponder) {
            rig.trustView.onIdentityGenerationRead = {
                val isAdmitted = rig.attempt.ownedResources.any { resource -> resource is TransportCiphers }
                if (isAdmitted) apply(rig, change)
            }
        }
        val initiator = initiatorThatChangesTrust(rig, change)
        val outcome = rig.start { if (isDeviceResponder) rig.exchange() else initiator.exchange() }
        rig.deliver(rig.turns())

        if (isDeviceResponder) {
            assertEquals(ErrorCode.UNTRUSTED_PEER, rig.readErrorFromDevice(), change.name)
            rig.peer.endOutput()
        }
        assertEquals(untrusted, outcome.failure(), change.name)
        if (!isDeviceResponder) assertTrue(rig.firstRecordTurn()().isNotEmpty())
        assertEquals(-1, rig.peer.read(ByteArray(1), 0, 1), change.name)
        val isReset = isDeviceResponder && standing == PeerStanding.UNKNOWN
        assertEquals(if (isReset) "aborted" else "closed", rig.device.ending, change.name)
        assertNothingLeft(rig.attempt)
    }

    private fun initiatorThatChangesTrust(
        rig: Rig,
        change: Change,
    ): ConnectionInitiator =
        ConnectionInitiator
            .builder()
            .attempt(rig.attempt)
            .connectionIntent(ConnectionIntent.Control(null))
            .trustObservation(rig.observing(ExpectedPeer.Unverified))
            .localDeviceHello(localHello)
            .encodeIntent { intent ->
                apply(rig, change)
                ConnectionIntentEncoder.encode(intent)
            }.build()

    private fun assertStoppedBeforeReturn(
        isDeviceResponder: Boolean,
        change: Change,
        standing: PeerStanding,
        hello: DeviceHello = peerHello,
    ) {
        val rig = trusting(isDeviceResponder, standing)
        val outcome = rig.start()
        rig.deliver(rig.turns())
        rig.peer.awaitOtherSideWaiting()

        apply(rig, change)
        rig.deliver(listOf(rig.firstRecordTurn(recordOf(hello))))

        assertIs<DeviceHello>(rig.readRecordFromDevice())
        assertEquals(ErrorCode.UNTRUSTED_PEER, rig.readErrorFromDevice(), change.name)
        rig.peer.endOutput()
        assertEquals(untrusted, outcome.failure(), change.name)
        val isReset = isDeviceResponder && standing == PeerStanding.UNKNOWN
        assertEquals(if (isReset) "aborted" else "closed", rig.device.ending, change.name)
        assertNothingLeft(rig.attempt)
    }

    private fun trusting(
        isDeviceResponder: Boolean,
        standing: PeerStanding,
    ): Rig {
        val rig = Rig(isDeviceResponder)
        rig.trustView.standings[remote] = standing
        return rig
    }

    private fun apply(
        rig: Rig,
        change: Change,
    ) {
        rig.trustView.onIdentityGenerationRead = {}
        when (change) {
            Change.RESET -> {
                rig.trustView.resetIdentity()
            }

            Change.REMOVAL -> {
                rig.trustView.revoke(remote)
            }

            Change.REMOVED_AND_TRUSTED_AGAIN -> {
                rig.trustView.revoke(remote)
                rig.trustView.standings[remote] = PeerStanding.TRUSTED_BY_PAIRING
            }

            Change.LOWERED_TRUST -> {
                rig.trustView.standings[remote] = PeerStanding.TRUSTED_FROM_OFFER
            }
        }
    }
}
