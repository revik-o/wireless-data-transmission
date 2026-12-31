package com.revik.wdt.session.opened

import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.ManualClock
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.trust.PeerStanding
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertSame

class BindingDeadlineTest : PipeGuardedTest() {
    private val missed = SessionFailure.BindingDeadlineMissed

    @Test
    fun `the session of a stranger ends 10 seconds after the deviceHello exchange unless bound`() {
        listOf(0L, 3_000L).forEach { exchangedAt ->
            val opened =
                OpenedRig(
                    PeerStanding.UNKNOWN,
                    arrangement =
                        RigArrangement(
                            exchangedAtMilliseconds = exchangedAt,
                            openedAtMilliseconds = exchangedAt + 4_000,
                        ),
                )

            assertSame(opened.clock, opened.handshake.clock)
            opened.clock.advanceTo(exchangedAt + 9_999)
            opened.assertOpen()
            opened.clock.advanceTo(exchangedAt + 10_000)

            opened.assertEnded(missed)
        }
    }

    @Test
    fun `the reader sees the deadline before the watchdog is woken, and the late offer is not delivered`() {
        val opened = OpenedRig(PeerStanding.UNKNOWN)

        opened.awaitReaderWaiting()
        opened.clock.moveWithoutWaking(9_999)
        opened.peerSends(Record.Ping)
        assertEquals(Record.Pong, opened.peerReads())
        opened.awaitReaderWaiting()
        opened.clock.moveWithoutWaking(10_000)
        opened.peerSends(cancelOf())

        opened.assertEnded(missed)
        assertEquals(emptyList(), opened.received().dropLast(1))
    }

    @Test
    fun `the deadline ends a session whose delivery is blocked`() {
        val opened = OpenedRig(PeerStanding.UNKNOWN)
        opened.peerSendsNumbered(1, 2)
        opened.awaitDeliveryBlocked()

        opened.clock.advanceTo(10_000)

        opened.assertReleased()
        assertEquals(missed.toString(), opened.received().last())
    }

    @Test
    fun `binding lifts the deadline, also while the binding message itself waits for the consumer`() {
        val opened = OpenedRig(PeerStanding.UNKNOWN)
        opened.peerSendsNumbered(1)
        opened.peerSends(cancelOf())
        opened.awaitDeliveryBlocked()

        opened.clock.advanceTo(60_000)

        val collected = opened.collecting()
        opened.peer.endOutput()
        val expected = listOf("1", "1", SessionFailure.PeerClosed.toString())
        assertEquals(expected, textsOf(guarded { collected.await() }))
    }

    @Test
    fun `a stranger that sends Pings without pause does not outlast the deadline`() {
        listOf(ManualClock::advanceTo, ManualClock::moveWithoutWaking).forEach { passTime ->
            val opened = OpenedRig(PeerStanding.UNKNOWN)
            val flood = opened.floodedWithPings()

            passTime(opened.clock, 10_000)

            opened.assertEnded(missed)
            guarded { flood.join() }
        }
    }
}
