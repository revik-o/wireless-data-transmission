package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoException
import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.TransportCiphers
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Deferred
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertIs
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class HandshakeRefusalTest : PipeGuardedTest() {
    private val refused = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)

    @Test
    fun `the error is the only record then the own direction ends and 5 seconds are waited for the end`() {
        listOf(PeerStanding.UNKNOWN to "aborted", PeerStanding.TRUSTED_FROM_OFFER to "closed")
            .forEach { (standing, ending) ->
                listOf(true, false).forEach { isPeerEnding ->
                    val rig = Rig(isDeviceResponder = true)
                    val outcome = refuse(rig, standing)

                    assertEquals(ErrorCode.UNTRUSTED_PEER, rig.readErrorFromDevice())
                    assertEquals(-1, rig.peer.read(ByteArray(1), 0, 1))
                    rig.peer.awaitOtherSideWaiting()
                    if (isPeerEnding) {
                        rig.peer.endOutput()
                    } else {
                        rig.clock.advanceTo(4_999)
                        assertNull(rig.device.ending)
                        rig.clock.advanceTo(5_000)
                        assertEquals(ending, rig.device.awaitEnding())
                    }

                    assertEquals(refused, outcome.failure())
                    assertEquals(ending, rig.device.ending)
                    assertNothingLeft(rig.attempt)
                }
            }
    }

    @Test
    fun `a peer that keeps sending is not waited for beyond 5 seconds`() {
        val rig = Rig(isDeviceResponder = true)
        val outcome = refuse(rig, PeerStanding.UNKNOWN)
        rig.readErrorFromDevice()
        rig.peer.awaitOtherSideWaiting()

        rig.clock.moveWithoutWaking(5_000)
        rig.peer.write(okPreamble)

        assertEquals(refused, outcome.failure())
        assertEquals("aborted", rig.device.ending)
    }

    @Test
    fun `the end of the handshake phase does not cut the wait for the end of the peer`() {
        val rig = Rig(isDeviceResponder = true)
        rig.trustView.visibility = DeviceVisibility.HIDDEN
        rig.trustView.standings[peerKeyPair.fingerprint] = PeerStanding.TRUSTED_FROM_OFFER
        val outcome = rig.start()
        val turns = rig.turns(ConnectionIntentEncoder.encode(ConnectionIntent.Presence))
        rig.deliver(turns.take(1))
        rig.peer.awaitOtherSideWaiting()
        rig.clock.advanceTo(4_000)
        rig.deliver(turns.subList(1, 2))
        rig.peer.awaitOtherSideWaiting()
        rig.clock.advanceTo(8_000)
        rig.deliver(turns.drop(2))
        rig.readErrorFromDevice()
        rig.peer.awaitOtherSideWaiting()

        rig.clock.advanceTo(12_999)
        assertNull(rig.device.ending)
        rig.clock.advanceTo(13_000)

        assertEquals("closed", rig.device.awaitEnding())
        assertEquals(refused, outcome.failure())
    }

    @Test
    fun `an error record that the peer does not take within 5 seconds is cut with a reset`() {
        val rig = Rig(isDeviceResponder = true, capacityBytes = 16)
        val outcome = refuse(rig, PeerStanding.TRUSTED_FROM_OFFER)
        rig.peer.awaitOtherSideBlockedWriting()

        rig.clock.advanceTo(5_000)

        assertEquals(refused, outcome.failure())
        assertEquals("aborted", rig.device.ending)
        assertNothingLeft(rig.attempt)
    }

    @Test
    fun `before the wait both ciphers and the handshake result are closed and the ciphers are dropped`() {
        val rig = Rig(isDeviceResponder = true, capacityBytes = 16)
        val outcome = refuse(rig, PeerStanding.UNKNOWN)
        rig.peer.awaitOtherSideBlockedWriting()
        val ciphers =
            rig.attempt.ownedResources
                .filterIsInstance<TransportCiphers>()
                .single()

        rig.readErrorFromDevice()
        rig.peer.awaitOtherSideWaiting()

        assertTrue(rig.attempt.ownedResources.none { resource -> resource is TransportCiphers })
        val received = assertFailsWith<CryptoException> { ciphers.receivingCipher.decryptInPlace(ByteArray(17), 0, 17) }
        val sent = assertFailsWith<CryptoException> { ciphers.sendingCipher.encryptFrame(okPreamble) }
        assertEquals(listOf(CryptoFailure.CLOSED, CryptoFailure.CLOSED), listOf(received.failure, sent.failure))
        val result =
            rig.attempt.ownedResources
                .filterIsInstance<HandshakeResult>()
                .single()
        assertFailsWith<CryptoException> { result.startSasExchange() }
        rig.peer.endOutput()
        assertEquals(refused, outcome.failure())
    }

    @Test
    fun `close or cancellation during the wait resets the connection of a stranger`() {
        listOf(true, false).forEach { isCancelled ->
            val rig = Rig(isDeviceResponder = true)
            val outcome = refuse(rig, PeerStanding.UNKNOWN)
            rig.readErrorFromDevice()
            rig.peer.awaitOtherSideWaiting()

            if (isCancelled) outcome.cancel() else rig.attempt.close()

            assertEnded(outcome, isCancelled)
            assertEquals("aborted", rig.device.ending)
        }
    }

    @Test
    fun `close or cancellation during the wait changes nothing for a trusted peer`() {
        listOf(true, false).forEach { isCancelled ->
            listOf(0L, 3_000L).forEach { askedAt ->
                val rig = Rig(isDeviceResponder = true)
                val outcome = refuse(rig, PeerStanding.TRUSTED_FROM_OFFER)
                rig.readErrorFromDevice()
                rig.peer.awaitOtherSideWaiting()
                rig.clock.advanceTo(askedAt)

                if (isCancelled) outcome.cancel() else rig.attempt.close()
                rig.clock.advanceTo(4_999)

                assertNull(rig.device.ending)
                assertFalse(outcome.isCompleted)
                rig.clock.advanceTo(5_000)
                assertEquals("closed", rig.device.awaitEnding())
                assertEnded(outcome, isCancelled)
                assertNothingLeft(rig.attempt)
            }
        }
    }

    @Test
    fun `after a cancellation the wait still ends with the peer's end or the clock`() {
        listOf(true, false).forEach { isPeerEnding ->
            val rig = Rig(isDeviceResponder = true)
            val outcome = refuse(rig, PeerStanding.TRUSTED_FROM_OFFER)
            rig.readErrorFromDevice()
            rig.peer.awaitOtherSideWaiting()

            outcome.cancel()
            if (isPeerEnding) {
                rig.peer.endOutput()
            } else {
                rig.clock.moveWithoutWaking(5_000)
                rig.peer.write(okPreamble)
            }

            assertEnded(outcome, isCancelled = true)
            assertEquals("closed", rig.device.ending)
        }
    }

    @Test
    fun `close or cancellation before the own direction has ended resets also a trusted peer`() {
        listOf(true, false).forEach { isCancelled ->
            val rig = Rig(isDeviceResponder = true, capacityBytes = 16)
            val outcome = refuse(rig, PeerStanding.TRUSTED_FROM_OFFER)
            rig.peer.awaitOtherSideBlockedWriting()

            if (isCancelled) outcome.cancel() else rig.attempt.close()

            assertEnded(outcome, isCancelled)
            assertEquals("aborted", rig.device.ending)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `an error record that returns after 5 seconds is followed by a reset although no watchdog ran`() {
        val rig = Rig(isDeviceResponder = true)
        var written = 0
        rig.device.afterWrite = { if (++written == 3) rig.clock.moveWithoutWaking(5_000) }
        val outcome = refuse(rig, PeerStanding.TRUSTED_FROM_OFFER)
        rig.peer.endOutput()

        assertEquals(refused, outcome.failure())
        assertEquals("aborted", rig.device.ending)
    }

    @Test
    fun `an accepted transfer is needed for transferData from a trusted device`() {
        val rig = Rig(isDeviceResponder = true)
        rig.trustView.standings[peerKeyPair.fingerprint] = PeerStanding.TRUSTED_BY_PAIRING
        val identifier = assertNotNull(TransferIdentifier.parse("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"))
        val outcome = rig.start()
        rig.deliver(rig.turns(ConnectionIntentEncoder.encode(ConnectionIntent.TransferData(identifier, 1))))

        assertEquals(ErrorCode.TRANSFER_NOT_FOUND, rig.readErrorFromDevice())
        rig.peer.endOutput()
        val failure = assertIs<SessionFailure.RefusedLocally>(outcome.failure())
        assertEquals(ErrorCode.TRANSFER_NOT_FOUND, failure.errorCode)
    }

    private fun assertEnded(
        outcome: Deferred<Result<EstablishedHandshake>>,
        isCancelled: Boolean,
    ) {
        if (isCancelled) {
            assertFailsWith<CancellationException> { outcome.outcome() }
        } else {
            assertEquals(refused, outcome.failure())
        }
    }

    private fun refuse(
        rig: Rig,
        standing: PeerStanding,
    ): Deferred<Result<EstablishedHandshake>> {
        rig.trustView.visibility = DeviceVisibility.HIDDEN
        if (standing != PeerStanding.UNKNOWN) rig.trustView.standings[peerKeyPair.fingerprint] = standing
        val intent =
            if (standing == PeerStanding.UNKNOWN) ConnectionIntent.Control(null) else ConnectionIntent.Presence
        val outcome = rig.start()
        rig.deliver(rig.turns(ConnectionIntentEncoder.encode(intent)))
        return outcome
    }
}
