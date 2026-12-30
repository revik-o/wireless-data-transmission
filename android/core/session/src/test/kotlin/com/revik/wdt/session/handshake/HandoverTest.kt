package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoException
import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeout
import java.util.concurrent.LinkedBlockingDeque
import java.util.concurrent.TimeUnit
import kotlin.coroutines.CoroutineContext
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertSame
import kotlin.test.assertTrue

private const val MAXIMUM_CALLER_STEPS = 100

private class SteppedDispatcher : CoroutineDispatcher() {
    private val tasks = LinkedBlockingDeque<Runnable>()

    override fun dispatch(
        context: CoroutineContext,
        block: Runnable,
    ) = tasks.put(block)

    fun runNext() = next().run()

    fun awaitTask() = tasks.putFirst(next())

    private fun next(): Runnable = assertNotNull(tasks.pollFirst(GUARD_SECONDS, TimeUnit.SECONDS), "no task came")
}

class HandoverTest : PipeGuardedTest() {
    @Test
    fun `a cancellation between any two steps of the caller leaves nothing without an owner`() {
        val handedOver = mutableListOf<Boolean>()
        while (handedOver.lastOrNull() != true) {
            assertTrue(handedOver.size < MAXIMUM_CALLER_STEPS, "nothing was handed over")
            handedOver.add(isHandedOverWhenCancelledAfter(handedOver.size + 1))
        }

        assertEquals(false, handedOver.first())
    }

    @Test
    fun `a cancellation that races the finish never leaves keys or a connection without an owner`() {
        repeat(500) { round -> assertOwnerAfterRace(round % 40) }
    }

    @Test
    fun `a callback that throws has its connection reset and its result closed`() {
        val abortFailures = listOf(null, Error("the abort broke"))
        listOf(PeerStanding.UNKNOWN, PeerStanding.TRUSTED_BY_PAIRING).forEach { standing ->
            abortFailures.forEach { abortFailure -> assertEndedByThrow(standing, abortFailure) }
        }
    }

    private fun assertEndedByThrow(
        standing: PeerStanding,
        abortFailure: Error?,
    ) {
        val rig = Rig(isDeviceResponder = true)
        rig.trustView.standings[peerKeyPair.fingerprint] = standing
        val responder = rig.responder()
        val broke = Throwable("the owner broke")
        var given: EstablishedHandshake? = null
        val outcome =
            rig.start {
                responder.exchange { result ->
                    given = result
                    rig.device.abortFailure = abortFailure
                    throw broke
                }
                error("the exchange returned")
            }
        rig.deliver(rig.wholeTurns())

        assertSame(broke, outcome.outcome().exceptionOrNull())
        assertEquals(if (abortFailure == null) "aborted" else "closed", rig.device.ending)
        val result = assertNotNull(given)
        assertClosed(result.ciphers)
        val refused = assertFailsWith<CryptoException> { result.startSasExchange() }
        assertEquals(CryptoFailure.CLOSED, refused.failure)
    }

    private fun assertOwnerAfterRace(yields: Int) {
        val rig = Rig(isDeviceResponder = true)
        val responder = rig.responder()
        var held: EstablishedHandshake? = null
        val running =
            exchangeScope.launch {
                withContext(rig.blockingDispatcher) { responder.exchange { result -> held = result } }
            }
        rig.deliver(rig.wholeTurns())
        repeat(yields) { Thread.yield() }
        running.cancel()
        join(running)

        assertOwnedOrClosed(rig, held)
    }

    private fun isHandedOverWhenCancelledAfter(steps: Int): Boolean {
        val rig = Rig(isDeviceResponder = true)
        val responder = rig.responder()
        val dispatcher = SteppedDispatcher()
        var held: EstablishedHandshake? = null
        val running = exchangeScope.launch(dispatcher) { responder.exchange { result -> held = result } }
        dispatcher.runNext()
        rig.deliver(rig.wholeTurns())
        repeat(steps - 1) { if (!running.isCompleted) dispatcher.runNext() }
        if (!running.isCompleted) dispatcher.awaitTask()
        running.cancel()
        while (!running.isCompleted) dispatcher.runNext()

        assertOwnedOrClosed(rig, held)
        return held != null
    }

    private fun assertOwnedOrClosed(
        rig: Rig,
        held: EstablishedHandshake?,
    ) {
        rig.trustView.handedOutKeyPairs.forEach(::assertWiped)
        if (held == null) {
            assertEquals("aborted", rig.device.ending)
            assertNothingLeft(rig.attempt)
        } else {
            assertNull(rig.device.ending)
            held.close()
            assertEquals("closed", rig.device.ending)
            assertClosed(held.ciphers)
        }
    }

    private fun join(running: Job) = runBlocking { withTimeout(GUARD_SECONDS * 1_000) { running.join() } }
}
