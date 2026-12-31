package com.revik.wdt.session.opened

import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.GUARD_SECONDS
import com.revik.wdt.session.handshake.NeverBlockedDispatcher
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.exchangeScope
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.cancel
import kotlinx.coroutines.joinAll
import kotlinx.coroutines.launch
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

private const val ROUNDS = 200
private const val RECORDS = 20
private const val ENDINGS = 4

class ThreadsTest : PipeGuardedTest() {
    @Test
    fun `a full blocking pool does not keep the watchdog from ending the session`() {
        Executors.newSingleThreadExecutor().asCoroutineDispatcher().use { blocking ->
            Executors.newSingleThreadExecutor().asCoroutineDispatcher().use { watchdog ->
                val isPoolFree = CountDownLatch(1)
                blocking.executor.execute { isPoolFree.await(GUARD_SECONDS, TimeUnit.SECONDS) }
                val opened =
                    OpenedRig { builder ->
                        builder.blockingDispatcher(blocking).watchdogDispatcher(NeverBlockedDispatcher(watchdog))
                    }

                opened.clock.advanceTo(120_000)

                assertEquals("aborted", opened.device.awaitEnding())
                assertEquals(listOf(SessionFailure.SilenceTimeout.toString()), opened.received())
                isPoolFree.countDown()
                opened.assertReleased()
            }
        }
    }

    @Test
    fun `reading and writing run on the injected blocking dispatcher`() {
        Executors.newFixedThreadPool(2) { task -> Thread(task, "blocking work") }.asCoroutineDispatcher().use { pool ->
            val opened = OpenedRig { builder -> builder.blockingDispatcher(pool) }
            opened.send(1)
            opened.peerReads()
            opened.awaitReaderWaiting()

            opened.session.close()
            opened.assertReleased()

            listOf(opened.device.readingThreads, opened.device.writingThreads).forEach { threads ->
                assertTrue(threads.any { name -> name.startsWith("blocking work") }, threads.toString())
            }
        }
    }

    @Test
    fun `no plain close can come before the reset while another thread ends the session`() {
        val scope = CoroutineScope(SupervisorJob() + dispatchers.computing)
        val opened = OpenedRig(PeerStanding.UNKNOWN, scope = scope)
        val isHeld = AtomicBoolean()
        opened.peerSendsNumbered(1, 2)
        opened.awaitDeliveryBlocked()
        opened.device.beforeAbort = {
            if (!isHeld.getAndSet(true)) {
                scope.cancel()
                guarded { opened.session.awaitReleased() }
            }
        }

        opened.session.close()

        opened.assertReleased()
    }

    @Test
    fun `a close that hangs in the abort of one session does not delay the deadline of another`() {
        Executors.newSingleThreadExecutor().asCoroutineDispatcher().use { watchdog ->
            val shared = NeverBlockedDispatcher(watchdog)
            val hanging = OpenedRig { builder -> builder.watchdogDispatcher(shared) }
            val other = OpenedRig { builder -> builder.watchdogDispatcher(shared) }
            val isHeld = AtomicBoolean()
            val isHanging = CountDownLatch(1)
            val isFree = CountDownLatch(1)
            hanging.device.beforeAbort = {
                if (!isHeld.getAndSet(true)) {
                    isHanging.countDown()
                    isFree.await(2 * GUARD_SECONDS, TimeUnit.SECONDS)
                }
            }
            val closer = thread { hanging.session.close() }
            check(isHanging.await(GUARD_SECONDS, TimeUnit.SECONDS))

            hanging.clock.advanceTo(120_000)
            other.clock.advanceTo(120_000)

            other.assertEnded(SessionFailure.SilenceTimeout)
            isFree.countDown()
            closer.join()
            hanging.assertEnded(SessionFailure.ClosedLocally)
        }
    }

    @Test
    fun `a flood of pings does not keep a close from ending the session`() {
        val opened = OpenedRig()
        val frames = (1..5_000).fold(ByteArray(0)) { bytes, number -> bytes + opened.frameOf(Record.Ping) }
        val flood = exchangeScope.launch(dispatchers.blockingWork) { opened.peer.write(frames) }
        opened.peerReads()

        opened.session.close()

        opened.assertEnded(SessionFailure.ClosedLocally)
        guarded { flood.join() }
    }

    @Test
    fun `sending, receiving, closing and cancelling at once leaves nothing open and no record twice`() {
        repeat(ROUNDS) { round -> playRound(round) }
    }

    private fun playRound(round: Int) {
        val scope = CoroutineScope(SupervisorJob() + dispatchers.computing)
        val opened = OpenedRig(scope = scope)
        val received = mutableListOf<SessionInbound>()
        val consumer =
            exchangeScope.launch(dispatchers.computing, CoroutineStart.UNDISPATCHED) {
                opened.session.records().collect { item -> received.add(item) }
            }
        val peer =
            exchangeScope.launch(dispatchers.blockingWork) {
                (1..RECORDS).forEach { number -> opened.peerSendsNumbered(number) }
                if (round % ENDINGS == 0) opened.peer.endOutput()
            }
        val sender =
            exchangeScope.launch(dispatchers.computing) {
                (1..RECORDS).forEach { number -> opened.session.send(numbered(number)) }
            }
        val closer = exchangeScope.launch(dispatchers.computing) { close(round, opened, scope, consumer) }

        guarded { joinAll(peer, sender, closer, consumer) }

        opened.assertReleased()
        val numbers = textsOf(received).mapNotNull { text -> text.toIntOrNull() }
        assertEquals((1..numbers.size).toList(), numbers, "round $round")
        if (round % ENDINGS == 0) assertEquals((1..RECORDS).toList(), numbers, "round $round")
    }

    private fun close(
        round: Int,
        opened: OpenedRig,
        scope: CoroutineScope,
        consumer: Job,
    ) = when (round % ENDINGS) {
        1 -> opened.session.close()
        2 -> consumer.cancel()
        3 -> scope.coroutineContext[Job]?.cancel()
        else -> Unit
    }
}
