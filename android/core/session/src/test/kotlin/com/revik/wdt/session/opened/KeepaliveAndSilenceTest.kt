package com.revik.wdt.session.opened

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.message.ControlMessageType
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.exchangeScope
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.launch
import kotlin.test.Test
import kotlin.test.assertEquals

private const val SMALL_PIPE_BYTES = 8

class KeepaliveAndSilenceTest : PipeGuardedTest() {
    @Test
    fun `an idle session sends a ping thirty seconds after the last send`() {
        val opened = OpenedRig()

        listOf(29_999L, 59_998L).forEachIndexed { number, instant ->
            opened.clock.advanceTo(instant)
            opened.send(number)
            assertEquals(number, opened.peerReadsNumber())
        }
        opened.clock.advanceTo(89_998)

        assertEquals(Record.Ping, opened.peerReads())
        opened.session.close()
        opened.assertReleased()
    }

    @Test
    fun `a transfer pings after fifteen seconds and ends after sixty of silence`() {
        val opened = OpenedRig()
        opened.session.setActivity(SessionActivity.TRANSFERRING)

        opened.clock.advanceTo(14_999)
        opened.send(1)
        assertEquals(1, opened.peerReadsNumber())
        opened.clock.advanceTo(29_999)
        assertEquals(Record.Ping, opened.peerReads())
        opened.clock.advanceTo(59_999)
        opened.assertOpen()
        opened.clock.advanceTo(60_000)

        opened.assertEnded(SessionFailure.SilenceTimeout)
    }

    @Test
    fun `an idle session that is set while the transfer deadline fires has the idle deadline`() {
        val opened = OpenedRig()
        opened.session.setActivity(SessionActivity.TRANSFERRING)
        opened.clock.advanceTo(59_999)
        opened.awaitWriterIdle()
        opened.setActivityOnRead(1, SessionActivity.IDLE)

        opened.clock.advanceTo(60_000)
        opened.clock.advanceTo(119_999)
        opened.assertOpen()
        opened.clock.advanceTo(120_000)

        opened.assertEnded(SessionFailure.SilenceTimeout)
    }

    @Test
    fun `a transfer that starts while the idle watch is awake has its deadline at once`() {
        listOf(1, 2).forEach { read ->
            val opened = OpenedRig()
            opened.clock.advanceTo(30_000)
            opened.setActivityOnRead(read, SessionActivity.TRANSFERRING)

            opened.clock.advanceTo(60_000)

            opened.assertEnded(SessionFailure.SilenceTimeout)
        }
    }

    @Test
    fun `a ping is answered with a pong and takes no place in the inbound queue`() {
        val opened = OpenedRig(PeerStanding.UNKNOWN)
        opened.peerSends(Record.Ping)
        assertEquals(Record.Pong, opened.peerReads())

        opened.peerSendsNumbered(1)
        repeat(40) { opened.peerSends(Record.Ping) }
        opened.peerSends(Record.Pong)
        opened.awaitReaderWaiting()
        opened.peer.endOutput()

        opened.assertReleased()
        assertEquals(listOf("1", "PeerClosed"), opened.received())
    }

    @Test
    fun `a pong is left out when the outbound queue is full`() {
        val opened = OpenedRig(capacityBytes = SMALL_PIPE_BYTES)
        opened.send(1)
        opened.awaitWriterStuck()
        (2..17).forEach { number -> opened.send(number) }

        opened.peerSends(Record.Ping)
        opened.awaitReaderWaiting()

        assertEquals((1..17).toList(), (1..17).map { opened.peerReadsNumber() })
        opened.send(18)
        assertEquals(18, opened.peerReadsNumber())
        opened.session.close()
        opened.assertReleased()
    }

    @Test
    fun `a peer that sends nothing ends the session after 120 seconds`() {
        listOf(PeerStanding.UNKNOWN, PeerStanding.TRUSTED_BY_PAIRING).forEach { standing ->
            val opened = OpenedRig(standing)
            opened.peerSends(cancelOf())
            opened.awaitWriterIdle()

            opened.clock.advanceTo(119_999)
            opened.assertOpen()
            opened.clock.advanceTo(120_000)

            opened.assertEnded(SessionFailure.SilenceTimeout)
        }
    }

    @Test
    fun `only a complete frame starts the silence timeout anew`() {
        val opened = OpenedRig()
        opened.clock.advanceTo(100_000)
        opened.peerSends(Record.Pong)
        opened.awaitWriterIdle()

        opened.clock.advanceTo(200_000)
        opened.peer.write(opened.frameOf(Record.Pong).copyOf(10))
        opened.awaitReaderWaiting()
        opened.clock.advanceTo(219_999)
        opened.assertOpen()
        opened.clock.advanceTo(220_000)

        opened.assertEnded(SessionFailure.SilenceTimeout)
    }

    @Test
    fun `a frame that completes after the end of the session is not decrypted`() {
        var decryptedFrames = 0
        val opened = OpenedRig { builder -> builder.decrypt { frame -> frame.size.also { decryptedFrames++ } } }
        val frame = framed(RecordCodec.encode(Record.ControlMessage(ByteArray(20))))
        opened.peer.write(frame.copyOf(2))
        opened.awaitReaderWaiting()
        opened.clock.moveWithoutWaking(120_000)

        opened.peer.write(frame.copyOfRange(2, frame.size))

        opened.assertEnded(SessionFailure.SilenceTimeout)
        assertEquals(0, decryptedFrames)
    }

    @Test
    fun `the reader ends a silent session at its deadline and not before, even without the watchdog`() {
        listOf(120_000L, 120_001L).forEach { instant ->
            val opened = OpenedRig()
            opened.clock.moveWithoutWaking(119_999)
            opened.peerSends(Record.Pong)
            opened.awaitReaderWaiting()
            opened.assertOpen()
            opened.clock.moveWithoutWaking(119_999 + instant)

            opened.peerSendsNumbered(1)

            opened.assertEnded(SessionFailure.SilenceTimeout)
        }
    }

    private fun OpenedRig.setActivityOnRead(
        number: Int,
        activity: SessionActivity,
    ) {
        val watchingThread = Thread.currentThread()
        var reads = 0
        clock.onRead = {
            if (Thread.currentThread() === watchingThread && ++reads == number) session.setActivity(activity)
        }
    }

    @Test
    fun `silence does not run while an answer waits for room behind a writer that makes progress`() {
        val opened = OpenedRig(capacityBytes = 30)
        opened.send(1)
        opened.awaitWriterStuck()
        (2..17).forEach { number -> opened.send(number) }
        (18..20).forEach { number ->
            exchangeScope.launch(dispatchers.immediate, CoroutineStart.UNDISPATCHED) {
                opened.session.send(numbered(number))
            }
        }
        opened.peerSends(sample(ControlMessageType.TRANSFER_PAUSE))
        opened.awaitDeliveryBlocked(stuckWriters = 1)

        (1..3).forEach { number ->
            opened.clock.advanceTo(number * 50_000L)
            opened.assertOpen()
            assertEquals(number, opened.peerReadsNumber())
            opened.awaitWriterStuck()
        }

        assertEquals((4..20).toList(), (4..20).map { turn -> opened.peerReadsNumber() })
        assertEquals(ErrorCode.UNEXPECTED_MESSAGE, opened.peerReadsError().code)
        opened.session.close()
    }
}
