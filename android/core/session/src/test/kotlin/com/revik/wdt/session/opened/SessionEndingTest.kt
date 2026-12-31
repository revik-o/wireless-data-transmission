package com.revik.wdt.session.opened

import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.InMemoryConnection
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.assertClosed
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineExceptionHandler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import java.io.IOException
import java.util.concurrent.ConcurrentLinkedQueue
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import kotlin.coroutines.CoroutineContext
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class SessionEndingTest : PipeGuardedTest() {
    private val uncaught = ConcurrentLinkedQueue<Throwable>()
    private val scope =
        CoroutineScope(
            Job() + dispatchers.computing + CoroutineExceptionHandler { context, thrown -> uncaught.add(thrown) },
        )

    private val endings =
        listOf<Pair<SessionFailure, (OpenedRig) -> Unit>>(
            SessionFailure.PeerClosed to { opened -> opened.peer.endOutput() },
            SessionFailure.SilenceTimeout to { opened -> opened.clock.advanceTo(120_000) },
            SessionFailure.ClosedLocally to { opened -> opened.session.close() },
        )

    private fun assertEndsAlone(breakConnection: (OpenedRig) -> Unit) {
        endings.forEach { (reason, end) ->
            val opened = OpenedRig(scope = scope)
            val sibling = OpenedRig(scope = scope)
            breakConnection(opened)

            end(opened)

            guarded { opened.session.awaitReleased() }
            assertEquals(listOf(reason.toString()), opened.received())
            assertClosed(opened.handshake.ciphers)
            assertEquals(emptyList(), uncaught.toList())
            sibling.send(1)
            assertEquals(1, sibling.peerReadsNumber())
            sibling.assertOpen()
            sibling.session.close()
            sibling.assertReleased()
        }
    }

    @Test
    fun `a connection whose close throws every time still ends and releases its session alone`() {
        assertEndsAlone { opened -> opened.device.closeFailsFromCall = 1 }
    }

    @Test
    fun `a connection whose close throws from its second call still ends and releases its session alone`() {
        assertEndsAlone { opened -> opened.device.closeFailsFromCall = 2 }
    }

    @Test
    fun `a connection whose abort throws still ends and releases its session alone`() {
        assertEndsAlone { opened -> opened.device.abortFailure = IOException("cannot abort") }
    }

    @Test
    fun `a throwable of the watchdog ends the session with that cause and stays inside the session`() {
        val opened = OpenedRig(scope = scope)
        val thrown = OutOfMemoryError()
        val isThrown = AtomicBoolean()
        opened.awaitReaderWaiting()
        opened.clock.onRead = { if (!isThrown.getAndSet(true)) throw thrown }

        opened.clock.advanceTo(30_000)

        opened.assertEnded(SessionFailure.Unexpected(thrown))
        assertEquals(emptyList(), uncaught.toList())
        assertTrue(scope.coroutineContext[Job]?.isActive == true)
    }

    @Test
    fun `a dispatcher that refuses work ends the session and leaves the scope of its caller working`() {
        val dispatched = AtomicInteger()
        val refusingTheSecondTask =
            object : CoroutineDispatcher() {
                override fun dispatch(
                    context: CoroutineContext,
                    block: Runnable,
                ) {
                    check(dispatched.incrementAndGet() != 2) { "no room for more work" }
                    dispatchers.blockingWork.dispatch(context, block)
                }
            }

        val opened = OpenedRig(scope = scope) { builder -> builder.blockingDispatcher(refusingTheSecondTask) }

        opened.assertReleased()
        assertEquals(emptyList(), uncaught.toList())
        assertTrue(scope.coroutineContext[Job]?.isActive == true)
    }

    @Test
    fun `two ends that overlap report the reason of the first one`() {
        val opened = OpenedRig()
        val isHeld = AtomicBoolean()
        opened.awaitReaderWaiting()
        opened.device.beforeAbort = { if (!isHeld.getAndSet(true)) opened.clock.advanceTo(120_000) }

        opened.session.close()

        opened.assertEnded(SessionFailure.ClosedLocally)
    }

    @Test
    fun `the reason of an end does not decide whether the received records are dropped`() {
        val inbound = Channel<SessionInbound>(1)
        val connection = InMemoryConnection.pair(1).first
        val ending = SessionEnding(connection, Channel(1), inbound)
        val queued = SessionInbound.Ended(SessionFailure.PeerClosed)
        inbound.trySend(queued)

        ending.end(SessionFailure.ClosedLocally)

        assertEquals(queued, inbound.tryReceive().getOrNull())
    }
}
