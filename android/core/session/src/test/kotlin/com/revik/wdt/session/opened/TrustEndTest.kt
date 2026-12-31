package com.revik.wdt.session.opened

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.exchangeScope
import com.revik.wdt.session.handshake.peerKeyPair
import com.revik.wdt.session.trust.FakeTrustView
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

private const val ROUNDS = 200

class TrustEndTest : PipeGuardedTest() {
    private val untrusted = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)
    private val revoke: (FakeTrustView) -> Unit = { view -> view.revoke(peerKeyPair.fingerprint) }
    private val broken: (FakeTrustView) -> Unit =
        { view -> view.onStandingOf = { fingerprint -> error("secret detail") } }
    private val failedStore = "Unexpected(cause=IllegalStateException)"
    private val stream = CompletableDeferred<Unit>()
    private val failuresOfTheStore =
        listOf<OpenedRig.() -> Unit>(
            {
                broken(trustView)
                peerSends(cancelOf())
            },
            {
                broken(trustView)
                send(3)
            },
            { broken(trustView) },
            { stream.complete(Unit) },
        )

    @Test
    fun `a removal ends an idle session without a message`() {
        listOf(revoke, FakeTrustView::resetIdentity).forEach { removal ->
            val opened = OpenedRig()
            assertFalse(opened.session.isTrustRemoved)

            opened.awaitWriterIdle()
            removal(opened.trustView)

            opened.assertEnded(untrusted)
            assertTrue(opened.session.isTrustRemoved)
        }
    }

    @Test
    fun `the comparison before each record ends a session when the notice is lost`() {
        val lowered: (FakeTrustView) -> Unit =
            { view -> view.standings[peerKeyPair.fingerprint] = PeerStanding.TRUSTED_FROM_OFFER }

        listOf(revoke, lowered).forEach { removal ->
            val opened = OpenedRig()
            opened.trustView.isLosingNotices = true
            opened.awaitWriterIdle()
            removal(opened.trustView)

            opened.peerSends(cancelOf())

            opened.assertReleased()
            assertEquals(listOf(untrusted.toString()), opened.received())
        }
    }

    @Test
    fun `received records that the consumer has not taken are dropped`() {
        listOf(false, true).forEach { isLosingNotices ->
            val opened = OpenedRig()
            opened.trustView.isLosingNotices = isLosingNotices
            opened.peerSendsNumbered(1, 2, 3)
            opened.awaitWriterIdle()

            revoke(opened.trustView)

            assertEquals(listOf(untrusted.toString()), opened.received())
            opened.assertReleased()
        }
    }

    @Test
    fun `a queued record is not written after a removal whose notice was lost`() {
        val opened = OpenedRig(capacityBytes = 30)
        opened.trustView.isLosingNotices = true
        opened.send(1)
        opened.awaitWriterStuck()
        opened.send(2)

        revoke(opened.trustView)

        assertEquals(1, opened.peerReadsNumber())
        opened.assertEnded(untrusted)
    }

    @Test
    fun `a removal between the handshake and the opening ends the session`() {
        val opened = OpenedRig(arrangement = RigArrangement(beforeOpening = revoke))

        opened.assertEnded(untrusted)
    }

    @Test
    fun `the session subscribes before comparing, so a removal between the two is not lost`() {
        val opened =
            opening { view ->
                var isRemoved = false
                view.onStandingOf = { fingerprint ->
                    if (!isRemoved) {
                        isRemoved = true
                        view.revoke(fingerprint)
                    }
                }
            }

        opened.assertEnded(untrusted)
    }

    @Test
    fun `a revocation stream that fails ends the session`() {
        val failure = IllegalStateException("closed store")

        val opened = opening { view -> view.onSubscribe = { flow { throw failure } } }

        opened.assertReleased()
        assertTrue(opened.received().last().startsWith("Unexpected"))
    }

    @Test
    fun `a revocation stream that ends is a failure of the trust store`() {
        val opened = opening { view -> view.onSubscribe = { emptyFlow() } }

        opened.assertReleased()
        assertEquals(listOf(failedStore), opened.received())
    }

    @Test
    fun `a trust store that throws at the opening ends that session alone`() {
        val scope = CoroutineScope(Job())

        val opened = OpenedRig(scope = scope, arrangement = RigArrangement(beforeOpening = broken))

        opened.assertReleased()
        assertEquals(listOf(failedStore), opened.received())
        assertTrue(opened.session.isTrustRemoved)
        assertTrue(scope.coroutineContext[Job]?.isActive == true)
    }

    @Test
    fun `a trust store that throws later ends the session and drops what was not taken`() {
        val failingStream: (FakeTrustView) -> Unit = { view ->
            view.onSubscribe = {
                flow {
                    stream.await()
                    error("secret detail")
                }
            }
        }
        failuresOfTheStore.forEach { fail ->
            val opened = opening(failingStream)
            opened.peerSendsNumbered(1, 2)
            opened.awaitWriterIdle()

            opened.fail()

            assertEquals(listOf(failedStore), opened.received())
            opened.assertReleased()
        }
    }

    @Test
    fun `a removal ends the session of a stranger that sends Pings without pause, with or without its notice`() {
        listOf(false, true).forEach { isLosingNotices ->
            val opened = OpenedRig(PeerStanding.UNKNOWN)
            opened.trustView.isLosingNotices = isLosingNotices
            val flood = opened.floodedWithPings()

            revoke(opened.trustView)

            opened.assertEnded(untrusted)
            guarded { flood.join() }
        }
    }

    @Test
    fun `a removal that races traffic in both directions always ends the session`() {
        repeat(ROUNDS) { round ->
            val opened = OpenedRig()
            val collected = opened.collecting()
            val sending = exchangeScope.launch(dispatchers.computing) { opened.session.send(numbered(round)) }
            val removing = exchangeScope.launch(dispatchers.computing) { revoke(opened.trustView) }
            opened.peerSendsNumbered(1, 2)

            opened.assertReleased()
            guarded {
                sending.join()
                removing.join()
            }
            assertEquals(untrusted.toString(), textsOf(guarded { collected.await() }).last(), "round $round")
        }
    }

    private fun opening(beforeOpening: (FakeTrustView) -> Unit) =
        OpenedRig(arrangement = RigArrangement(beforeOpening = beforeOpening))
}
