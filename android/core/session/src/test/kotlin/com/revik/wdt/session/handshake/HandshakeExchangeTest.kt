package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoException
import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentDecoder
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.FakeTrustView
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.asCoroutineDispatcher
import java.util.concurrent.Executors
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertIs
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

private const val TOKEN_TEXT = "JBSWY3DPEHPK3PXPJBSWY3DPEE"

class HandshakeExchangeTest : PipeGuardedTest() {
    private val intent = ConnectionIntent.Control(PairingToken.parse(TOKEN_TEXT))

    @Test
    fun `two peers complete the exchange and hand over working ciphers`() {
        val rig = Rig(isDeviceResponder = false)
        val responder =
            ConnectionResponder
                .builder()
                .attempt(attemptOver(rig.peer, rig.clock))
                .trustView(FakeTrustView(peerKeyPair))
                .localDeviceHello(peerHello)
                .build()
        val responding = rig.start { responder.exchange() }
        val expectedPeer = rig.observing(ExpectedPeer.Fingerprint(peerKeyPair.fingerprint))
        val initiated = rig.start { rig.initiator(intent, expectedPeer).exchange() }.completed()
        val responded = responding.completed()

        rig.attempt.close()
        assertSides(initiated, responded)
        assertNull(rig.device.ending)
        val frame = initiated.ciphers.sendingCipher.encryptFrame(okPreamble)
        val length = responded.ciphers.receivingCipher.decryptInPlace(frame, 2, frame.size - 2)
        assertContentEquals(okPreamble, frame.copyOfRange(2, 2 + length))
        initiated.startSasExchange().close()
        initiated.close()
        assertEquals("closed", rig.device.ending)
        assertClosed(initiated.ciphers)
        responded.close()
        val refused = assertFailsWith<CryptoException> { responded.startSasExchange() }
        assertEquals(CryptoFailure.CLOSED, refused.failure)
        val values = listOf(initiated, responded, responded.connectionIntent)
        assertTrue(values.none { value -> TOKEN_TEXT in value.toString() })
    }

    private fun assertSides(
        initiated: EstablishedHandshake,
        responded: EstablishedHandshake,
    ) {
        val seen = listOf<Any>(initiated.remoteFingerprint, responded.remoteFingerprint, responded.connectionIntent)
        assertEquals(listOf(peerKeyPair.fingerprint, deviceKeyPair.fingerprint, ConnectionIntent.Control(null)), seen)
        val own = listOf(initiated.ownFingerprint, responded.ownFingerprint)
        assertEquals(listOf(deviceKeyPair.fingerprint, peerKeyPair.fingerprint), own)
        val roles = listOf(initiated.role, responded.role)
        assertEquals(listOf(ConnectionRole.INITIATOR, ConnectionRole.RESPONDER), roles)
        val hellos = listOf(initiated.remoteDeviceHello, responded.remoteDeviceHello)
        assertEquals(listOf(peerHello, localHello), hellos)
    }

    @Test
    fun `the initiator asks trust after message 2 and before message 3`() {
        val expectedDevice = ExpectedPeer.Fingerprint(peerKeyPair.fingerprint)
        listOf(
            Triple(expectedDevice, SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER), "closed"),
            Triple(
                ExpectedPeer.Fingerprint(deviceKeyPair.fingerprint),
                SessionFailure.Handshake(HandshakeFailureKind.REMOTE_KEY_MISMATCH),
                "aborted",
            ),
        ).forEach { (expectedPeer, refusal, ending) ->
            val rig = Rig(isDeviceResponder = false)
            val asked = mutableListOf<Any>()
            rig.trustView.onStandingOf = { fingerprint -> asked.add(fingerprint to rig.peer.unreadCount) }
            val initiator = rig.initiator(ConnectionIntent.Presence, rig.observing(expectedPeer))
            val outcome = rig.start { initiator.exchange() }
            rig.deliver(rig.turns())

            assertEquals(refusal, outcome.failure())
            val expected = if (ending == "closed") listOf<Any>(peerKeyPair.fingerprint to 0) else emptyList()
            assertEquals(expected, asked)
            assertEquals(0, rig.peer.unreadCount)
            assertEquals(ending, rig.device.ending)
            assertEquals(2, rig.attempt.ownedResources.size)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `a trust view that throws in the responder check leaves no result and nothing open`() {
        listOf(AssertionError("trust view broke"), CancellationException("stop")).forEach { expected ->
            val rig = Rig(isDeviceResponder = true)
            val asked = mutableListOf<Any>()
            rig.trustView.onStandingOf = { fingerprint ->
                asked.add(fingerprint to rig.peer.unreadCount)
                throw expected
            }
            val outcome = rig.start()
            rig.deliver(rig.turns())

            val thrown = assertNotNull(outcome.outcome().exceptionOrNull())
            assertEquals(expected.javaClass to expected.message, thrown.javaClass to thrown.message)
            assertEquals(listOf<Any>(peerKeyPair.fingerprint to 0), asked)
            assertEquals("aborted", rig.device.ending)
            assertEquals(2, rig.attempt.ownedResources.size)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `the arrays that carried the pairing token are wiped in both roles`() {
        val token = """{"connectionPurpose":"control","pairingToken":"$TOKEN_TEXT"}""".encodeToByteArray()
        listOf(token, "{$TOKEN_TEXT".encodeToByteArray()).forEach { payload ->
            val rig = Rig(isDeviceResponder = true)
            var received = ByteArray(0)
            val responder =
                ConnectionResponder
                    .builder()
                    .attempt(rig.attempt)
                    .trustView(rig.trustView)
                    .localDeviceHello(localHello)
                    .decodeIntent { bytes ->
                        received = bytes
                        ConnectionIntentDecoder.decode(bytes)
                    }.build()
            val outcome = rig.start { responder.exchange() }
            rig.deliver(rig.wholeTurns(payload))

            assertEquals(payload === token, outcome.outcome().isSuccess)
            assertContentEquals(ByteArray(payload.size), received)
        }
        listOf(false, true).forEach { isWriteFailing -> assertSentPayloadWiped(isWriteFailing) }
    }

    private fun assertSentPayloadWiped(isWriteFailing: Boolean) {
        val rig = Rig(isDeviceResponder = false)
        var sent = ByteArray(0)
        val initiator =
            ConnectionInitiator
                .builder()
                .attempt(rig.attempt)
                .connectionIntent(intent)
                .trustObservation(rig.observing(ExpectedPeer.Fingerprint(peerKeyPair.fingerprint)))
                .encodeIntent { connectionIntent ->
                    if (isWriteFailing) rig.attempt.close()
                    ConnectionIntentEncoder.encode(connectionIntent).also { bytes -> sent = bytes }
                }.localDeviceHello(localHello)
                .build()
        val outcome = rig.start { initiator.exchange() }
        rig.deliver(if (isWriteFailing) rig.turns() else rig.wholeTurns())

        assertEquals(!isWriteFailing, outcome.outcome().isSuccess)
        assertTrue(sent.isNotEmpty() && sent.all { byte -> byte == 0.toByte() })
    }

    @Test
    fun `an unverified peer may only be asked for a control session`() {
        val rig = Rig(isDeviceResponder = false)

        assertFailsWith<IllegalArgumentException> { rig.initiator(ConnectionIntent.Presence) }
    }

    @Test
    fun `reads and asks trust only on the injected dispatcher and runs once`() {
        val executor = Executors.newSingleThreadExecutor { task -> Thread(task, "handshake-blocking") }
        executor.asCoroutineDispatcher().use { dispatcher ->
            val rig = Rig(isDeviceResponder = true, blockingDispatcher = dispatcher)
            var askingThread = ""
            rig.trustView.onStandingOf = { fingerprint -> askingThread = Thread.currentThread().name }
            val responder = rig.responder()
            val outcome = rig.start { responder.exchange() }
            rig.deliver(rig.wholeTurns())
            outcome.completed()

            val threads = rig.device.readingThreads + askingThread
            assertTrue(threads.all { thread -> thread.startsWith("handshake-blocking") })
            val repeated = rig.start { responder.exchange() }.outcome().exceptionOrNull()
            assertIs<IllegalStateException>(repeated)
        }
    }
}
