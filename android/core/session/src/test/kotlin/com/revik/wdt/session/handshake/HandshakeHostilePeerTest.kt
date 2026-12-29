package com.revik.wdt.session.handshake

import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import com.sun.management.ThreadMXBean
import java.lang.management.ManagementFactory
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

class HandshakeHostilePeerTest {
    @Test
    fun `an end of the peer between and inside messages is reported as closed by the peer`() {
        forEachWait { isDeviceResponder, delivered ->
            listOf(false, true).forEach { isCutInside ->
                val rig = Rig(isDeviceResponder)
                val outcome = rig.start()
                val turns = rig.turns()
                rig.deliver(turns.take(delivered))
                if (isCutInside) rig.peer.write(turns[delivered]().copyOf(3))
                rig.peer.endOutput()

                assertEquals(SessionFailure.PeerClosed, outcome.failure())
                assertEquals("aborted", rig.device.ending)
            }
        }
    }

    @Test
    fun `a third message whose payload does not parse is refused`() {
        listOf("{}", """{"connectionPurpose":"presence","pairingToken":"x"}""", "[").forEach { payload ->
            val rig = Rig(isDeviceResponder = true)
            val outcome = rig.start()
            rig.deliver(rig.turns(payload.encodeToByteArray()))

            assertEquals(failed(HandshakeFailureKind.PAYLOAD_INVALID), outcome.failure(), payload)
        }
    }

    @Test
    fun `a low order key in message 1 ends the handshake before message 2 is sent`() {
        val rig = Rig(isDeviceResponder = true)
        val outcome = rig.start()
        rig.peer.write(okPreamble + framed(ByteArray(32)))

        assertEquals(failed(HandshakeFailureKind.LOW_ORDER_KEY), outcome.failure())
        assertContentEquals(okPreamble, rig.readFromDevice(rig.peer.unreadCount))
    }

    @Test
    fun `a flipped byte is a decryption failure in both roles`() {
        listOf(false to 1, true to 2).forEach { (isDeviceResponder, position) ->
            val rig = Rig(isDeviceResponder)
            val outcome = rig.start()
            val turns = rig.turns()
            rig.deliver(turns.take(position))
            val message = turns[position]()
            message[message.lastIndex] = (message.last().toInt() xor 1).toByte()
            rig.peer.write(message)

            assertEquals(failed(HandshakeFailureKind.DECRYPTION_FAILED), outcome.failure())
        }
    }

    @Test
    fun `a version refusal is all that the responder sends and nothing else is read first`() {
        val refusals =
            listOf(
                Triple(0, true, SessionFailure.VersionUnsupported),
                Triple(1, false, SessionFailure.PeerBusy),
            )
        refusals.forEach { (version, isServing, refusal) ->
            listOf(true, false).forEach { doesPeerEnd ->
                val rig = Rig(isDeviceResponder = true)
                val responder = rig.responder(isServing)
                val outcome = rig.start { responder.exchange() }
                rig.peer.write(okPreamble.copyOf().also { preamble -> preamble[4] = version.toByte() })
                val answer = rig.readFromDevice(okPreamble.size)
                val status = if (version == 0) 1 else 2
                assertContentEquals(byteArrayOf(0x57, 0x44, 0x54, 0x32, 0, status.toByte(), 0, 0), answer)
                assertEquals(-1, rig.peer.read(ByteArray(1), 0, 1))
                rig.peer.awaitOtherSideWaiting()
                if (doesPeerEnd) rig.peer.endOutput() else rig.clock.advanceTo(5_000)

                assertEquals(refusal, outcome.failure())
                assertEquals(if (doesPeerEnd) "closed" else "aborted", rig.device.ending)
            }
        }
    }

    @Test
    fun `an initiator that is refused sends nothing after its preamble and closes`() {
        val rig = Rig(isDeviceResponder = false)
        val outcome = rig.start()
        rig.peer.write(byteArrayOf(0x57, 0x44, 0x54, 0x32, 0, 1, 0, 0))

        assertEquals(SessionFailure.VersionUnsupported, outcome.failure())
        assertContentEquals(okPreamble, rig.readFromDevice(rig.peer.unreadCount))
        assertEquals("closed", rig.device.ending)
    }

    @Test
    fun `a refused frame length allocates nothing for the body`() {
        val threads = ManagementFactory.getThreadMXBean() as ThreadMXBean
        val allocated =
            List(2) {
                val (device, peer) = InMemoryConnection.pair(Int.MAX_VALUE)
                peer.write(byteArrayOf(-1, -1))
                val reader = FrameReader(device) {}
                val before = threads.currentThreadAllocatedBytes
                assertFailsWith<SessionException> { reader.readFrame(96..96, SessionFailure.PeerClosed) }
                threads.currentThreadAllocatedBytes - before
            }.last()

        assertTrue(allocated < 32_768, "allocated $allocated bytes")
    }

    private fun failed(kind: HandshakeFailureKind) = SessionFailure.Handshake(kind)
}
