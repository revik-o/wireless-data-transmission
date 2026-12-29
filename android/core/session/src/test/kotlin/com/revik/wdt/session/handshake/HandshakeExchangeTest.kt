package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.asCoroutineDispatcher
import java.util.concurrent.Executors
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

private const val TOKEN_TEXT = "JBSWY3DPEHPK3PXPJBSWY3DPEE"

class HandshakeExchangeTest {
    private val intent = ConnectionIntent.Control(PairingToken.parse(TOKEN_TEXT))

    @Test
    fun `two peers complete the exchange and hand over working ciphers`() {
        val rig = Rig(isDeviceResponder = false)
        val responder =
            ConnectionResponder
                .builder()
                .attempt(attemptOver(rig.peer, rig.clock))
                .staticKeyPair(peerKeyPair)
                .trustPoint { remoteFingerprint, connectionIntent -> null }
                .build()
        val responding = rig.start { responder.exchange() }
        val initiated = rig.start { rig.initiator(intent).exchange() }.completed()
        val responded = responding.completed()

        rig.attempt.close()
        val seen = listOf<Any>(initiated.remoteFingerprint, responded.remoteFingerprint, responded.connectionIntent)
        assertEquals(listOf(peerKeyPair.fingerprint, deviceKeyPair.fingerprint, intent), seen)
        assertNull(rig.device.ending)
        val frame =
            initiated.handshakeResult.transportKeys
                .takeCiphers()
                .sendingCipher
                .encryptFrame(okPreamble)
        val receiving =
            responded.handshakeResult.transportKeys
                .takeCiphers()
                .receivingCipher
        val length = receiving.decryptInPlace(frame, 2, frame.size - 2)
        assertContentEquals(okPreamble, frame.copyOfRange(2, 2 + length))
        val values = listOf(initiated, responded, responded.connectionIntent)
        assertTrue(values.none { value -> TOKEN_TEXT in value.toString() })
    }

    @Test
    fun `the initiator asks trust after message 2 and before message 3`() {
        listOf(
            SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER) to "closed",
            SessionFailure.Handshake(HandshakeFailureKind.REMOTE_KEY_MISMATCH) to "aborted",
        ).forEach { (refusal, ending) ->
            val rig = Rig(isDeviceResponder = false)
            val asked = mutableListOf<Any>()
            val initiator =
                rig.initiator(intent) { remoteFingerprint ->
                    asked.add(remoteFingerprint to rig.peer.unreadCount)
                    refusal
                }
            val outcome = rig.start { initiator.exchange() }
            rig.deliver(rig.turns())

            assertEquals(refusal, outcome.failure())
            assertEquals(listOf<Any>(peerKeyPair.fingerprint to 0), asked)
            assertEquals(0, rig.peer.unreadCount)
            assertEquals(ending, rig.device.ending)
            assertEquals(1, rig.attempt.ownedResources.size)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `a responder trust point that refuses or throws leaves no result and nothing open`() {
        val refusal = SessionException(SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER))
        listOf(refusal, AssertionError("trust view broke"), CancellationException("stop")).forEach { expected ->
            val rig = Rig(isDeviceResponder = true)
            val asked = mutableListOf<Any>()
            val responder =
                rig.responder { remoteFingerprint, connectionIntent ->
                    asked.add(listOf(remoteFingerprint, connectionIntent, rig.peer.unreadCount))
                    if (expected === refusal) ErrorCode.UNTRUSTED_PEER else throw expected
                }
            val outcome = rig.start { responder.exchange() }
            rig.deliver(rig.turns())

            val thrown = assertNotNull(outcome.outcome().exceptionOrNull())
            assertEquals(expected.javaClass to expected.message, thrown.javaClass to thrown.message)
            assertEquals(listOf<Any>(listOf(peerKeyPair.fingerprint, ConnectionIntent.Control(null), 0)), asked)
            assertEquals("aborted", rig.device.ending)
            assertEquals(2, rig.attempt.ownedResources.size)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `reads and asks trust only on the injected dispatcher and runs once`() {
        val executor = Executors.newSingleThreadExecutor { task -> Thread(task, "handshake-blocking") }
        executor.asCoroutineDispatcher().use { dispatcher ->
            val rig = Rig(isDeviceResponder = true, blockingDispatcher = dispatcher)
            var askingThread = ""
            val responder =
                rig.responder { remoteFingerprint, connectionIntent ->
                    askingThread = Thread.currentThread().name
                    null
                }
            val outcome = rig.start { responder.exchange() }
            rig.deliver(rig.turns())
            outcome.completed()

            val threads = rig.device.readingThreads + askingThread
            assertTrue(threads.all { thread -> thread.startsWith("handshake-blocking") })
            val repeated = rig.start { responder.exchange() }.outcome().exceptionOrNull()
            assertIs<IllegalStateException>(repeated)
        }
    }
}
