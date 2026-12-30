package com.revik.wdt.session.handshake

import com.revik.wdt.session.SessionFailure
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Deferred
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull

class PreambleRefusalTest : PipeGuardedTest() {
    private val refusals =
        listOf(
            Triple(0, true, SessionFailure.VersionUnsupported),
            Triple(1, false, SessionFailure.PeerBusy),
        )

    @Test
    fun `the responder keeps its direction open and resets when the peer has ended`() {
        forEachRefusal { rig, outcome, refusal ->
            rig.peer.endOutput()

            assertRefused(rig, outcome, refusal)
        }
    }

    @Test
    fun `the reset comes 5 seconds after the answer and not before`() {
        forEachRefusal { rig, outcome, refusal ->
            rig.clock.advanceTo(4_999)
            assertNull(rig.device.ending)
            rig.clock.advanceTo(5_000)

            assertEquals("aborted", rig.device.awaitEnding())
            assertRefused(rig, outcome, refusal)
        }
    }

    @Test
    fun `the reset comes at the 513th byte and not at the 512th`() {
        forEachRefusal { rig, outcome, refusal ->
            rig.peer.write(ByteArray(512))
            rig.peer.awaitOtherSideWaiting()
            assertNull(rig.device.ending)
            rig.peer.write(ByteArray(88))

            assertRefused(rig, outcome, refusal)
            assertEquals(87, rig.device.unreadCount)
        }
    }

    @Test
    fun `the end of the handshake phase comes first and the outcome stays the refusal`() {
        forEachRefusal(startedAt = 7_000, answeredAt = 8_000) { rig, outcome, refusal ->
            rig.clock.advanceTo(9_999)
            assertNull(rig.device.ending)
            rig.clock.advanceTo(10_000)

            assertEquals("aborted", rig.device.awaitEnding())
            assertRefused(rig, outcome, refusal)
        }
    }

    @Test
    fun `close and cancellation end the wait with a reset`() {
        listOf(true, false).forEach { isCancelled ->
            forEachRefusal { rig, outcome, refusal ->
                if (isCancelled) outcome.cancel() else rig.attempt.close()

                if (isCancelled) {
                    assertFailsWith<CancellationException> { outcome.outcome() }
                    assertEquals("aborted", rig.device.ending)
                } else {
                    assertRefused(rig, outcome, refusal)
                }
            }
        }
    }

    private fun assertRefused(
        rig: Rig,
        outcome: Deferred<Result<EstablishedHandshake>>,
        refusal: SessionFailure,
    ) {
        assertEquals(refusal, outcome.failure())
        assertEquals("aborted", rig.device.ending)
        assertFalse(rig.device.isOutputEnded)
    }

    private fun forEachRefusal(
        startedAt: Long = 0,
        answeredAt: Long = 0,
        check: (Rig, Deferred<Result<EstablishedHandshake>>, SessionFailure) -> Unit,
    ) {
        refusals.forEach { (version, isServing, refusal) ->
            val rig = Rig(isDeviceResponder = true)
            rig.clock.advanceTo(startedAt)
            val responder = rig.responder(isServing)
            val outcome = rig.start { responder.exchange() }
            rig.peer.awaitOtherSideWaiting()
            rig.clock.advanceTo(answeredAt)
            rig.peer.write(okPreamble.copyOf().also { preamble -> preamble[4] = version.toByte() })
            val answer = rig.readFromDevice(okPreamble.size)
            val status = if (version == 0) 1 else 2
            assertContentEquals(byteArrayOf(0x57, 0x44, 0x54, 0x32, 0, status.toByte(), 0, 0), answer)
            rig.peer.awaitOtherSideWaiting()
            assertFalse(rig.device.isOutputEnded)
            assertNull(rig.device.ending)

            check(rig, outcome, refusal)
        }
    }
}
