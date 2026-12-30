package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoException
import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.InitiatorHandshake
import com.revik.wdt.crypto.NoiseHandshake
import com.revik.wdt.crypto.ResponderHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import java.io.Closeable
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertIs
import kotlin.test.assertNotNull

class HandshakeCloseTest : PipeGuardedTest() {
    @Test
    fun `close or cancellation while a read blocks is what the caller gets and wipes the handshake`() {
        forEachWait { isDeviceResponder, delivered ->
            listOf(true, false).forEach { isCancelled ->
                val rig = Rig(isDeviceResponder)
                val thrown = CompletableDeferred<Throwable>()
                val running =
                    rig.start {
                        runCatching { rig.exchange() }.onFailure { failure -> thrown.complete(failure) }.getOrThrow()
                    }
                rig.deliver(rig.turns().take(delivered))
                rig.peer.awaitOtherSideWaiting()

                if (isCancelled) running.cancel() else rig.attempt.close()

                val caught = thrown.outcome()
                if (isCancelled) {
                    assertIs<CancellationException>(caught)
                } else {
                    assertEquals(SessionFailure.ClosedLocally, assertIs<SessionException>(caught).failure)
                }
                assertEquals("aborted", rig.device.ending)
                assertNoFurtherStep(rig.attempt, delivered)
            }
        }
    }

    @Test
    fun `close after any write of the device stops the handshake and each frame is one write`() {
        listOf(false to 4, true to 3).forEach { (isDeviceResponder, writeCount) ->
            repeat(writeCount + 1) { closedAfter ->
                val rig = Rig(isDeviceResponder)
                var written = 0
                rig.device.afterWrite = { if (written++ == closedAfter) rig.attempt.close() }
                val outcome = rig.start()
                try {
                    rig.deliver(rig.wholeTurns())
                } catch (ignored: SessionException) {
                    assertEquals(SessionFailure.PeerClosed, ignored.failure)
                }

                if (closedAfter < writeCount) {
                    assertEquals(SessionFailure.ClosedLocally, outcome.failure())
                    assertNothingLeft(rig.attempt)
                } else {
                    outcome.completed()
                    assertEquals(writeCount, written)
                }
            }
        }
    }

    @Test
    fun `close from inside a trust point gives no result in either role`() {
        listOf(false, true).forEach { isDeviceResponder ->
            val rig = Rig(isDeviceResponder)
            rig.trustView.onStandingOf = { fingerprint ->
                rig.attempt.close()
                assertNothingLeft(rig.attempt)
            }
            val outcome = rig.start()
            rig.deliver(rig.turns())

            assertEquals(SessionFailure.ClosedLocally, outcome.failure())
            assertEquals(0, rig.peer.unreadCount)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `close before the exchange sends and asks nothing`() {
        val rig = Rig(isDeviceResponder = false)
        rig.attempt.close()

        assertEquals(SessionFailure.ClosedLocally, rig.start().failure())
        assertEquals(0, rig.peer.unreadCount)
    }

    @Test
    fun `an attempt closed or out of time after the last message asks no trust`() {
        listOf(false, true).forEach { isDeviceResponder ->
            listOf(true, false).forEach { isClosing -> assertNotAsked(isDeviceResponder, isClosing) }
        }
    }

    private fun assertNotAsked(
        isDeviceResponder: Boolean,
        isClosing: Boolean,
    ) {
        val rig = Rig(isDeviceResponder)
        var isAsked = false
        rig.trustView.onStandingOf = { fingerprint -> isAsked = true }
        rig.clock.onRead = {
            if (rig.attempt.ownedResources.any(::hasLastMessage)) {
                rig.clock.onRead = {}
                if (isClosing) rig.attempt.close() else rig.clock.moveWithoutWaking(10_000)
            }
        }
        val outcome = rig.start()
        rig.deliver(rig.turns())

        val missed = SessionFailure.Handshake(HandshakeFailureKind.DEADLINE)
        assertEquals(if (isClosing) SessionFailure.ClosedLocally else missed, outcome.failure())
        assertFalse(isAsked)
    }

    private fun hasLastMessage(resource: Closeable): Boolean =
        resource is HandshakeResult || (resource as? InitiatorHandshake)?.remoteStaticPublicKey() != null

    private fun assertNoFurtherStep(
        attempt: HandshakeAttempt,
        delivered: Int,
    ) {
        assertEquals(2 * minOf(delivered, 1), attempt.ownedResources.size)
        attempt.ownedResources.filterIsInstance<StaticKeyPair>().forEach(::assertWiped)
        attempt.ownedResources.filterIsInstance<NoiseHandshake>().forEach { noise ->
            val refused =
                assertFailsWith<CryptoException> {
                    when {
                        noise is InitiatorHandshake -> assertNotNull(noise.readSecondMessage(ByteArray(96)))
                        delivered == 1 -> (noise as ResponderHandshake).readFirstMessage(ByteArray(32))
                        else -> assertNotNull((noise as ResponderHandshake).readThirdMessage(ByteArray(65)))
                    }
                }
            assertEquals(CryptoFailure.HANDSHAKE_OUT_OF_ORDER, refused.failure)
        }
    }
}
