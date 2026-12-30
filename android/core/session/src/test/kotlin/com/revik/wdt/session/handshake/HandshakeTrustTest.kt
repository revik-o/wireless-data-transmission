package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.PeerStanding
import com.revik.wdt.session.trust.SessionScope
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotEquals

class HandshakeTrustTest : PipeGuardedTest() {
    private val remote = peerKeyPair.fingerprint
    private val expected = ExpectedPeer.Fingerprint(remote)
    private val refused = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)

    @Test
    fun `the initiator gives presence only to a peer trusted by pairing`() {
        PeerStanding.entries.forEach { standing ->
            val rig = Rig(isDeviceResponder = false)
            rig.trustView.standings[remote] = standing
            val initiator = rig.initiator(ConnectionIntent.Presence, rig.observing(expected))
            val outcome = rig.start { initiator.exchange() }
            val isAdmitted = standing == PeerStanding.TRUSTED_BY_PAIRING
            rig.deliver(if (isAdmitted) rig.wholeTurns() else rig.turns())

            if (isAdmitted) {
                val admission = outcome.completed().admission
                assertEquals(standing to SessionScope.INITIATED, admission.admittedStanding to admission.scope)
            } else {
                assertEquals(refused, outcome.failure(), standing.name)
                assertEquals(0, rig.peer.unreadCount)
            }
        }
    }

    @Test
    fun `the initiator sends no third message after a change since before the connection`() {
        listOf(true, false).forEach { isReset ->
            val rig = Rig(isDeviceResponder = false)
            val observation = rig.observing(expected)
            if (isReset) rig.trustView.resetIdentity() else rig.trustView.revoke(remote)
            val initiator = rig.initiator(observation = observation)
            val outcome = rig.start { initiator.exchange() }
            rig.deliver(rig.turns())

            assertEquals(refused, outcome.failure())
            assertEquals(0, rig.peer.unreadCount)
        }
    }

    @Test
    fun `without an expected fingerprint a removal counts from message 2 on`() {
        listOf(false, true).forEach { isDuringCheck ->
            val rig = Rig(isDeviceResponder = false)
            val observation = rig.observing(ExpectedPeer.Unverified)
            if (isDuringCheck) {
                rig.trustView.onStandingOf = { fingerprint -> rig.trustView.revoke(fingerprint) }
            } else {
                rig.trustView.revoke(remote)
            }
            val initiator = rig.initiator(observation = observation)
            val outcome = rig.start { initiator.exchange() }
            rig.deliver(if (isDuringCheck) rig.turns() else rig.wholeTurns())

            if (isDuringCheck) {
                assertEquals(refused, outcome.failure())
            } else {
                val admission = outcome.completed().admission
                val scope = SessionScope.INITIATED_UNVERIFIED_FOR_PAIRING_ONLY
                assertEquals(scope to 1L, admission.scope to admission.revocationCount)
            }
        }
    }

    @Test
    fun `an identity reset while the responder waits refuses the peer with a record under the old key`() {
        listOf(0, 1, 2).forEach { delivered ->
            val rig = Rig(isDeviceResponder = true)
            rig.trustView.standings[remote] = PeerStanding.TRUSTED_BY_PAIRING
            val oldFingerprint = rig.trustView.ownKeyPair.fingerprint
            val outcome = rig.start()
            val turns = rig.turns()
            rig.deliver(turns.take(delivered))
            rig.peer.awaitOtherSideWaiting()

            rig.trustView.resetIdentity()
            rig.deliver(turns.drop(delivered))

            assertEquals(ErrorCode.UNTRUSTED_PEER, rig.readErrorFromDevice())
            rig.peer.endOutput()
            assertEquals(refused, outcome.failure())
            assertNotEquals(oldFingerprint, rig.trustView.ownKeyPair.fingerprint)
            rig.trustView.handedOutKeyPairs.forEach(::assertWiped)
        }
    }

    @Test
    fun `the initiator records the identity generation from before the connection`() {
        val rig = Rig(isDeviceResponder = false)
        rig.trustView.identityGeneration = 7
        val outcome = rig.start()
        rig.deliver(rig.wholeTurns())

        assertEquals(7L, outcome.completed().admission.identityGeneration)
    }

    @Test
    fun `an identity reset just after the key pair was copied refuses the peer`() {
        val rig = Rig(isDeviceResponder = true)
        rig.trustView.onKeyPairCopied = {
            rig.trustView.onKeyPairCopied = {}
            rig.trustView.resetIdentity()
        }
        val outcome = rig.start()
        rig.deliver(rig.turns())

        assertEquals(ErrorCode.UNTRUSTED_PEER, rig.readErrorFromDevice())
        rig.peer.endOutput()
        assertEquals(refused, outcome.failure())
    }

    @Test
    fun `the own key is the key pair of this handshake also after a reset`() {
        listOf(false, true).forEach { isDeviceResponder ->
            val rig = Rig(isDeviceResponder)
            var questions = 0
            rig.trustView.onStandingOf = { fingerprint -> questions++ }
            val outcome = rig.start()
            val turns = rig.turns(keyPair = deviceKeyPair)
            rig.deliver(turns.dropLast(1))
            rig.peer.awaitOtherSideWaiting()

            rig.trustView.resetIdentity()
            rig.deliver(turns.takeLast(1))

            if (isDeviceResponder) {
                assertEquals(ErrorCode.UNTRUSTED_PEER, rig.readErrorFromDevice())
                rig.peer.endOutput()
                assertEquals(refused, outcome.failure())
            } else {
                val mismatch = SessionFailure.Handshake(HandshakeFailureKind.REMOTE_KEY_MISMATCH)
                assertEquals(mismatch, outcome.failure())
            }
            assertEquals(0, questions)
        }
    }

    @Test
    fun `an offered token leaves neither role with the result`() {
        listOf(false, true).forEach { isDeviceResponder ->
            val rig = Rig(isDeviceResponder)
            val offered = ConnectionIntent.Control(PairingToken.parse("JBSWY3DPEHPK3PXPJBSWY3DPEE"))
            val initiator = rig.initiator(offered, rig.observing(expected))
            val outcome = rig.start { if (isDeviceResponder) rig.responder().exchange() else initiator.exchange() }
            rig.deliver(rig.wholeTurns(ConnectionIntentEncoder.encode(offered)))

            assertEquals(ConnectionIntent.Control(null), outcome.completed().connectionIntent)
        }
    }

    @Test
    fun `a pairing token is not offered to a peer of unknown fingerprint`() {
        val rig = Rig(isDeviceResponder = false)
        val offered = ConnectionIntent.Control(PairingToken.parse("JBSWY3DPEHPK3PXPJBSWY3DPEE"))

        assertFailsWith<IllegalArgumentException> { rig.initiator(offered) }
    }

    @Test
    fun `a refusal that is decided after the handshake phase sends nothing`() {
        val rig = Rig(isDeviceResponder = true)
        rig.trustView.visibility = DeviceVisibility.HIDDEN
        rig.trustView.onStandingOf = { fingerprint -> rig.clock.moveWithoutWaking(10_000) }
        val outcome = rig.start()
        rig.deliver(rig.turns())

        assertEquals(SessionFailure.Handshake(HandshakeFailureKind.DEADLINE), outcome.failure())
        assertEquals(0, rig.peer.unreadCount)
    }

    @Test
    fun `an admitted responder hands over the scope and the recorded trust`() {
        val rig = Rig(isDeviceResponder = true)
        val outcome = rig.start()
        rig.deliver(rig.wholeTurns())

        val admission = outcome.completed().admission
        val handedOver = listOf(admission.scope, admission.admittedStanding, admission.admittedPairingToken)
        assertEquals(listOf(SessionScope.UNKNOWN_VISIBLE_TO_EVERYONE, PeerStanding.UNKNOWN, null), handedOver)
    }
}
