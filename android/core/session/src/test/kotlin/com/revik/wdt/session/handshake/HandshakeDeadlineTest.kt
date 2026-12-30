package com.revik.wdt.session.handshake

import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull

private const val FRAME_LIMIT = 5_000L
private const val PHASE_LIMIT = 10_000L

class HandshakeDeadlineTest : PipeGuardedTest() {
    private val missed = SessionFailure.Handshake(HandshakeFailureKind.DEADLINE)

    @Test
    fun `silence before each message fails exactly at the frame deadline and not before`() {
        forEachWait { isDeviceResponder, delivered ->
            listOf(FRAME_LIMIT - 1, FRAME_LIMIT).forEach { waited ->
                val rig = Rig(isDeviceResponder)
                val outcome = rig.start()
                val turns = rig.wholeTurns()
                rig.deliver(turns.take(delivered))
                rig.peer.awaitOtherSideWaiting()

                rig.clock.advanceTo(waited)
                if (waited < FRAME_LIMIT) {
                    rig.deliver(turns.drop(delivered))
                    outcome.completed()
                } else {
                    assertEquals(missed, outcome.failure())
                    assertEquals("aborted", rig.device.ending)
                }
            }
        }
    }

    @Test
    fun `a connection instant in the future does not stretch the phase`() {
        val clock = ManualClock()
        val deadlines = HandshakeDeadlines(clock, 60_000)

        clock.advanceTo(PHASE_LIMIT - 1)
        deadlines.requireWithinPhase()
        clock.advanceTo(PHASE_LIMIT)

        assertEquals(missed, assertFailsWith<SessionException> { deadlines.requireWithinPhase() }.failure)
    }

    @Test
    fun `bytes that arrive at the frame deadline are too late although the watchdog has not run`() {
        forEachWait { isDeviceResponder, delivered ->
            listOf(1, Int.MAX_VALUE).forEach { sentBytes -> assertLate(isDeviceResponder, delivered, sentBytes) }
        }
    }

    private fun assertLate(
        isDeviceResponder: Boolean,
        delivered: Int,
        sentBytes: Int,
    ) {
        val rig = Rig(isDeviceResponder)
        val outcome = rig.start()
        val turns = rig.turns()
        rig.deliver(turns.take(delivered))
        rig.peer.awaitOtherSideWaiting()

        rig.clock.moveWithoutWaking(FRAME_LIMIT)
        val frame = turns[delivered]()
        rig.peer.write(frame.copyOf(minOf(sentBytes, frame.size)))

        assertEquals(missed, outcome.failure())
    }

    @Test
    fun `single bytes buy no time for a frame`() {
        forEachWait { isDeviceResponder, delivered ->
            val rig = Rig(isDeviceResponder)
            val outcome = rig.start()
            val turns = rig.turns()
            rig.deliver(turns.take(delivered))
            val frame = turns[delivered]()
            listOf(1_000L, 2_000L, 3_000L, FRAME_LIMIT - 1).forEachIndexed { index, time ->
                rig.peer.awaitOtherSideWaiting()
                rig.clock.advanceTo(time)
                rig.peer.write(byteArrayOf(frame[index]))
            }
            rig.peer.awaitOtherSideWaiting()

            rig.clock.advanceTo(FRAME_LIMIT)

            assertEquals(missed, outcome.failure())
        }
    }

    @Test
    fun `the phase ends at ten seconds although every frame is in time and a partial frame restarts nothing`() {
        listOf(PHASE_LIMIT - 1, PHASE_LIMIT).forEach { completedAt ->
            val rig = Rig(isDeviceResponder = true)
            val outcome = rig.start()
            val turns = rig.wholeTurns()
            listOf(4_000L, 8_000L).forEachIndexed { index, time ->
                rig.peer.awaitOtherSideWaiting()
                rig.clock.advanceTo(time)
                rig.deliver(listOf(turns[index]))
            }
            val frame = turns[2]()
            rig.peer.awaitOtherSideWaiting()
            rig.clock.advanceTo(9_000)
            rig.peer.write(frame.copyOfRange(0, 1))
            rig.peer.awaitOtherSideWaiting()

            rig.clock.advanceTo(completedAt)

            if (completedAt < PHASE_LIMIT) {
                rig.peer.write(frame.copyOfRange(1, frame.size))
                rig.deliver(turns.drop(3))
                outcome.completed()
            } else {
                assertEquals(missed, outcome.failure())
            }
        }
    }

    @Test
    fun `a handshake that reaches ten seconds after its last frame sends nothing more and is not handed over`() {
        listOf(false, true).forEach { isDeviceResponder ->
            listOf(PHASE_LIMIT - 1, PHASE_LIMIT).forEach { decidedAt -> assertDecided(isDeviceResponder, decidedAt) }
        }
    }

    private fun assertDecided(
        isDeviceResponder: Boolean,
        decidedAt: Long,
    ) {
        val rig = Rig(isDeviceResponder)
        rig.trustView.onStandingOf = { fingerprint -> rig.clock.moveWithoutWaking(decidedAt) }
        val outcome = rig.start()
        rig.deliver(if (decidedAt < PHASE_LIMIT) rig.wholeTurns() else rig.turns())

        if (decidedAt < PHASE_LIMIT) {
            outcome.completed()
        } else {
            assertEquals(missed, outcome.failure())
            assertEquals(0, rig.peer.unreadCount)
        }
    }

    @Test
    fun `close and the phase deadline both end a write that the peer never takes`() {
        listOf(false, true).forEach { isClosing ->
            val rig = Rig(isDeviceResponder = false, capacityBytes = 4)
            val outcome = rig.start()
            rig.peer.awaitOtherSideBlockedWriting()

            if (isClosing) rig.attempt.close() else rig.clock.advanceTo(PHASE_LIMIT)

            assertEquals(if (isClosing) SessionFailure.ClosedLocally else missed, outcome.failure())
        }
    }

    @Test
    fun `a write after a complete frame has until the end of the phase`() {
        val rig = Rig(isDeviceResponder = true, capacityBytes = 16)
        val outcome = rig.start()
        rig.deliver(rig.turns().take(2))
        rig.peer.awaitOtherSideBlockedWriting()

        rig.clock.advanceTo(FRAME_LIMIT)
        assertNull(rig.device.ending)
        rig.clock.advanceTo(PHASE_LIMIT)

        assertEquals(missed, outcome.failure())
    }

    @Test
    fun `the ten seconds count from the instant the connection was established`() {
        listOf(8_000L, PHASE_LIMIT).forEach { startedAt ->
            val rig = Rig(isDeviceResponder = false)
            rig.clock.advanceTo(startedAt)
            val outcome = rig.start()
            if (startedAt < PHASE_LIMIT) rig.peer.awaitOtherSideWaiting()

            rig.clock.advanceTo(PHASE_LIMIT)

            assertEquals(missed, outcome.failure())
            assertEquals(if (startedAt < PHASE_LIMIT) okPreamble.size else 0, rig.peer.unreadCount)
        }
    }
}
