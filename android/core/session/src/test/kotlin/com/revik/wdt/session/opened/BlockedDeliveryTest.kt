package com.revik.wdt.session.opened

import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.NeverBlockedDispatcher
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.cancel
import java.util.concurrent.Executor
import java.util.concurrent.LinkedBlockingQueue
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

private const val SMALL_PIPE_BYTES = 8

class BlockedDeliveryTest : PipeGuardedTest() {
    private val connectionFailed = SessionFailure.ConnectionFailed(writerFailure).toString()

    private fun blockedStranger(capacityBytes: Int = Int.MAX_VALUE): OpenedRig {
        val opened = OpenedRig(PeerStanding.UNKNOWN, capacityBytes)
        opened.peerSends(cancelOf())
        opened.peerSendsNumbered(2)
        opened.awaitDeliveryBlocked()
        return opened
    }

    @Test
    fun `a slow consumer has no deadline, the pings go on and every record arrives in order`() {
        val opened = blockedStranger()
        opened.peerSendsNumbered(3)

        (1..20).forEach { turn ->
            opened.clock.advanceTo(turn * 30_000L)
            assertEquals(Record.Ping, opened.peerReads())
            opened.awaitDeliveryBlocked()
        }
        opened.assertOpen()
        val collected = opened.collecting()
        opened.awaitReaderWaiting()
        opened.clock.advanceTo(719_999)
        opened.assertOpen()
        opened.clock.advanceTo(720_000)

        val expected = listOf("1", "2", "3", SessionFailure.SilenceTimeout.toString())
        assertEquals(expected, textsOf(guarded { collected.await() }))
        opened.assertReleased()
    }

    @Test
    fun `the silence timeout starts anew when the queue takes a record that waited as the last frame`() {
        val opened = blockedStranger()
        opened.clock.advanceTo(600_000)
        opened.awaitDeliveryBlocked()
        val collected = opened.collecting()
        opened.awaitReaderWaiting()
        opened.clock.advanceTo(719_999)
        opened.assertOpen()
        opened.clock.advanceTo(720_000)

        val expected = listOf("1", "2", SessionFailure.SilenceTimeout.toString())
        assertEquals(expected, textsOf(guarded { collected.await() }))
        opened.assertReleased()
    }

    @Test
    fun `the record that waits for room is dropped also for a consumer that takes the records right at the end`() {
        val turns = LinkedBlockingQueue<Runnable>()
        val heldBack = NeverBlockedDispatcher(Executor(turns::add).asCoroutineDispatcher())
        val opened = OpenedRig(PeerStanding.UNKNOWN) { builder -> builder.watchdogDispatcher(heldBack) }
        while (turns.isNotEmpty()) turns.remove().run()
        opened.peerSendsNumbered(1, 2)
        opened.awaitDeliveryBlocked()
        opened.handshake.ciphers.sendingCipher
            .close()

        opened.send(3)
        opened.awaitDeliveryBlocked()

        assertEquals(listOf("1", SessionFailure.Cryptography(CryptoFailure.CLOSED).toString()), opened.received())
        while (turns.isNotEmpty()) turns.remove().run()
        opened.assertReleased()
    }

    @Test
    fun `only an unknown initiator of a session is held back after one record instead of sixteen`() {
        listOf(
            Triple(PeerStanding.TRUSTED_BY_PAIRING, true, 16),
            Triple(PeerStanding.UNKNOWN, false, 16),
            Triple(PeerStanding.UNKNOWN, true, 1),
        ).forEach { (standing, isDeviceResponder, capacity) ->
            val opened = OpenedRig(standing, isDeviceResponder = isDeviceResponder)

            (1..capacity).forEach { number -> opened.peerSendsNumbered(number) }
            opened.awaitReaderWaiting()
            opened.peerSendsNumbered(capacity + 1)
            opened.awaitDeliveryBlocked()

            opened.session.close()
            opened.assertReleased()
        }
    }

    @Test
    fun `cancelling the scope of a blocked session releases that session and drops the queued records`() {
        val scope = CoroutineScope(Job() + dispatchers.computing)
        val opened = OpenedRig(PeerStanding.UNKNOWN, scope = scope)
        opened.peerSendsNumbered(1, 2)
        opened.awaitDeliveryBlocked()

        scope.cancel()

        opened.assertReleased()
        assertEquals(listOf("ClosedLocally"), opened.received())
    }

    @Test
    fun `a close by this side ends a blocked session at once and drops the queued records`() {
        val opened = blockedStranger()

        opened.session.close()

        opened.assertReleased()
        assertEquals(listOf("ClosedLocally"), opened.received())
    }

    @Test
    fun `a writer failure ends a blocked session at once, without the record that waits for room`() {
        val opened = blockedStranger()
        opened.device.writeFailure = writerFailure

        opened.clock.advanceTo(30_000)

        opened.assertReleased()
        assertEquals(listOf("1", connectionFailed), opened.received())
    }

    @Test
    fun `a queue that fills after a writer failure ends the session at once`() {
        val opened = OpenedRig(PeerStanding.UNKNOWN)
        opened.failWriter()

        opened.peerSendsNumbered(1, 2)

        opened.assertReleased()
        assertEquals(listOf("1", connectionFailed), opened.received())
    }

    @Test
    fun `a write stall ends a blocked session`() {
        val opened = OpenedRig(PeerStanding.UNKNOWN, SMALL_PIPE_BYTES)
        opened.send(1)
        opened.awaitWriterStuck()
        opened.peerSends(cancelOf())
        opened.peerSendsNumbered(2)
        opened.awaitDeliveryBlocked(stuckWriters = 1)

        opened.clock.advanceTo(59_999)
        opened.assertOpen()
        opened.clock.advanceTo(60_000)

        opened.assertReleased()
        assertEquals(listOf("1", SessionFailure.WriteStall.toString()), opened.received())
    }

    @Test
    fun `a writer that fails after the queue has taken the waiting record does not end the session at once`() {
        val opened = OpenedRig(PeerStanding.UNKNOWN)
        opened.peerSendsNumbered(1, 2)
        opened.awaitDeliveryBlocked()
        val collected = opened.collecting()
        opened.awaitReaderWaiting()

        opened.failWriter()
        opened.peerSendsNumbered(3)
        opened.awaitReaderWaiting()

        assertNull(opened.device.ending)
        opened.clock.advanceTo(5_000)
        val expected = listOf("1", "2", "3", SessionFailure.ConnectionFailed(writerFailure).toString())
        assertEquals(expected, textsOf(guarded { collected.await() }))
    }
}
