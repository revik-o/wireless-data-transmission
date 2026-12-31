package com.revik.wdt.session.opened

import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.message.ControlMessageType
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.exchangeScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

private const val SMALL_PIPE_BYTES = 8

class SendingTest : PipeGuardedTest() {
    private val connectionFailed = SessionFailure.ConnectionFailed(writerFailure)

    private fun withFullQueue(): OpenedRig {
        val opened = OpenedRig(capacityBytes = SMALL_PIPE_BYTES)
        opened.send(1)
        opened.awaitWriterStuck()
        (2..17).forEach { number -> assertEquals(SendOutcome.QUEUED, opened.send(number)) }
        return opened
    }

    private fun OpenedRig.suspendedSend(number: Int) =
        exchangeScope.async(start = CoroutineStart.UNDISPATCHED) { session.send(numbered(number)) }

    @Test
    fun `a send suspends behind sixteen queued records and a close answers that send with closed`() {
        val opened = withFullQueue()
        val suspended = opened.suspendedSend(18)
        assertFalse(suspended.isCompleted)

        opened.session.close()

        assertEquals(SendOutcome.CLOSED, guarded { suspended.await() })
        assertEquals(SendOutcome.CLOSED, opened.send(19))
        opened.assertEnded(SessionFailure.ClosedLocally)
    }

    @Test
    fun `a caller that is cancelled while waiting for room stays cancelled and the session goes on`() {
        val opened = withFullQueue()
        var isAnswered = false
        val suspended =
            exchangeScope.launch(start = CoroutineStart.UNDISPATCHED) {
                opened.session.send(numbered(18))
                isAnswered = true
            }

        guarded { suspended.cancelAndJoin() }
        assertFalse(isAnswered)
        assertEquals((1..17).toList(), (1..17).map { opened.peerReadsNumber() })
        opened.send(19)
        assertEquals(19, opened.peerReadsNumber())
        opened.session.close()
        opened.assertReleased()
    }

    @Test
    fun `a record that cannot be encoded is refused to the caller and the session goes on`() {
        val opened = OpenedRig()

        val oversized =
            ErrorMessage
                .builder()
                .code(ErrorCode.INTERNAL_ERROR)
                .detail("x".repeat(2_000))
                .build()

        assertFailsWith<EncodingException> { guarded { opened.session.send(oversized) } }
        opened.send(1)

        assertEquals(1, opened.peerReadsNumber())
        opened.session.close()
        opened.assertReleased()
    }

    @Test
    fun `a write without progress for sixty seconds ends the session with a write stall`() {
        val opened = OpenedRig(capacityBytes = SMALL_PIPE_BYTES)
        opened.send(1)
        opened.awaitWriterStuck()

        opened.clock.advanceTo(59_999)
        opened.assertOpen()
        opened.clock.advanceTo(60_000)

        opened.assertEnded(SessionFailure.WriteStall)
    }

    @Test
    fun `a cipher that fails while a record is written ends the session at once`() {
        val opened = OpenedRig()
        opened.handshake.ciphers.sendingCipher
            .close()

        opened.send(1)

        opened.assertEnded(SessionFailure.Cryptography(CryptoFailure.CLOSED))
    }

    @Test
    fun `the watchdog may not share the dispatcher of the blocking work`() {
        assertFailsWith<IllegalArgumentException> {
            OpenedRig { builder -> builder.blockingDispatcher(dispatchers.immediate) }
        }
    }

    @Test
    fun `records still arrive after a writer failure and the session ends five seconds later`() {
        val opened = OpenedRig()
        opened.failWriter()
        val collected = opened.collecting()

        opened.peerSendsNumbered(1, 2)
        opened.awaitReaderWaiting()
        opened.clock.advanceTo(4_999)
        opened.assertOpen()
        opened.clock.advanceTo(5_000)

        assertEquals(listOf("1", "2", connectionFailed.toString()), textsOf(guarded { collected.await() }))
        opened.assertReleased()
    }

    @Test
    fun `a write that fails late leaves the reader its five seconds, without the stall of that write`() {
        val opened = OpenedRig(capacityBytes = SMALL_PIPE_BYTES)
        opened.send(1)
        opened.awaitWriterStuck()
        opened.clock.advanceTo(58_000)
        opened.device.afterWrite = { throw writerFailure }

        opened.peerReads()
        guarded {
            do {
                val outcome = opened.session.send(numbered(2))
            } while (outcome == SendOutcome.QUEUED)
        }
        opened.clock.advanceTo(62_999)
        opened.assertOpen()
        opened.clock.advanceTo(63_000)

        opened.assertEnded(connectionFailed)
    }

    @Test
    fun `a flood does not keep the reader from a write stall`() {
        val opened = OpenedRig(capacityBytes = SMALL_PIPE_BYTES)
        opened.send(1)
        opened.awaitWriterStuck()
        opened.awaitReaderWaiting()
        opened.clock.moveWithoutWaking(60_000)

        opened.peer.write((1..100).fold(ByteArray(0)) { frames, number -> frames + opened.frameOf(Record.Ping) })

        opened.assertEnded(SessionFailure.WriteStall)
        assertTrue(opened.device.unreadCount > 0)
    }

    @Test
    fun `a flood does not keep the reader from the end that follows a writer failure`() {
        val opened = OpenedRig()
        opened.failWriter()
        opened.awaitReaderWaiting()
        opened.clock.moveWithoutWaking(5_000)

        opened.peer.write((1..100).fold(ByteArray(0)) { frames, number -> frames + opened.frameOf(Record.Ping) })

        opened.assertEnded(connectionFailed)
        assertTrue(opened.device.unreadCount > 0)
    }

    @Test
    fun `a message binds before waiting for room, and a cancelled send leaves the session bound`() {
        val decision = sample(ControlMessageType.TRANSFER_DECISION)
        val opened = initiatorRig(capacityBytes = SMALL_PIPE_BYTES)
        opened.send(1)
        opened.awaitWriterStuck()
        (2..17).forEach { number -> opened.send(number) }
        val offering =
            exchangeScope.launch(dispatchers.immediate, CoroutineStart.UNDISPATCHED) {
                opened.session.send(sample(ControlMessageType.TRANSFER_OFFER))
            }

        opened.peerSends(decision)
        opened.awaitReaderWaiting()
        guarded { offering.cancelAndJoin() }

        assertEquals((1..17).toList(), (1..17).map { turn -> opened.peerReadsNumber() })
        assertEquals(SendOutcome.REFUSED, guarded { opened.session.send(cancelOf(OTHER_TRANSFER)) })
        opened.peerSends(decision)
        opened.peer.endOutput()
        val expected = listOf("transferDecision", "transferDecision", SessionFailure.PeerClosed.toString())
        assertEquals(expected, opened.received())
    }
}
