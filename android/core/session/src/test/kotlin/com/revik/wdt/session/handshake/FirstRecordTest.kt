package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import com.revik.wdt.session.trust.ExpectedPeer
import kotlinx.coroutines.CancellationException
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertIs
import kotlin.test.assertNull
import kotlin.test.assertTrue

private val roles = listOf(false, true)

class FirstRecordTest : PipeGuardedTest() {
    private val violation = SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION)

    @Test
    fun `a first frame below 17 and above 4113 bytes is refused before its body is read`() {
        roles.forEach { isDeviceResponder ->
            listOf(16, 17, 4_113, 4_114).forEach { length ->
                val rig = Rig(isDeviceResponder)
                val outcome = rig.start()
                rig.deliver(rig.turns())
                rig.peer.write(framed(ByteArray(length)))

                assertEquals(violation, outcome.failure(), "$length")
                assertEquals(if (length in 17..4_113) 0 else length, rig.device.unreadCount, "$length")
                assertEquals("aborted", rig.device.ending)
                assertNothingLeft(rig.attempt)
            }
        }
    }

    @Test
    fun `a deviceHello of 4096 bytes of JSON completes and one byte more does not`() {
        roles.forEach { isDeviceResponder ->
            listOf(4_096, 4_097).forEach { byteCount ->
                val rig = Rig(isDeviceResponder)
                val outcome = rig.start()
                val start = recordOf(peerHello).decodeToString().dropLast(1) + ""","padding":""""
                val record = start + "p".repeat(byteCount + 1 - start.length - 2) + """"}"""
                rig.deliver(rig.turns() + rig.firstRecordTurn(record.encodeToByteArray()))

                if (byteCount == 4_096) {
                    assertEquals(peerHello, outcome.completed().remoteDeviceHello)
                } else {
                    assertEquals(violation, outcome.failure())
                    assertEquals(byteCount + 17, rig.device.unreadCount)
                }
            }
        }
    }

    @Test
    fun `any other first record ends the session`() {
        val refusal = recordOf(ErrorMessage.builder().code(ErrorCode.UNTRUSTED_PEER).build())
        val records =
            listOf(
                RecordCodec.encode(Record.Ping),
                byteArrayOf(1) + """{"type":"deviceHello"}""".encodeToByteArray(),
                byteArrayOf(1) + """{"type":"futureMessage"}""".encodeToByteArray(),
                byteArrayOf(1) + "[]".encodeToByteArray(),
            )
        roles.forEach { isDeviceResponder ->
            val rejected = if (isDeviceResponder) records + listOf(refusal) else records
            rejected.forEachIndexed { index, record ->
                val rig = Rig(isDeviceResponder)
                val outcome = rig.start()
                rig.deliver(rig.turns() + rig.firstRecordTurn(record))

                assertEquals(violation, outcome.failure(), "record $index")
                assertEquals("aborted", rig.device.ending)
                assertNothingLeft(rig.attempt)
            }
        }
    }

    @Test
    fun `an error of the responder is a refusal that is not answered`() {
        val broken = byteArrayOf(1) + """{"type":"error","code":"untrustedPeer","extra":1e999}""".encodeToByteArray()
        val limit = recordOf(ErrorMessage.builder().code(ErrorCode.LIMIT_EXCEEDED).build())
        listOf(limit to ErrorCode.LIMIT_EXCEEDED, broken to ErrorCode.INTERNAL_ERROR).forEach { (record, code) ->
            val rig = Rig(isDeviceResponder = false)
            val outcome = rig.start()
            rig.deliver(rig.turns() + rig.firstRecordTurn(record))

            assertEquals(SessionFailure.RefusedByPeer(code), outcome.failure())
            assertIs<DeviceHello>(rig.readRecordFromDevice())
            assertEquals(-1, rig.peer.read(ByteArray(1), 0, 1))
            assertEquals("aborted", rig.device.ending)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `without a first record the phase deadline and not a frame deadline ends the wait`() {
        roles.forEach { isDeviceResponder ->
            val rig = Rig(isDeviceResponder)
            val outcome = rig.start()
            rig.deliver(rig.turns())
            rig.peer.awaitOtherSideWaiting()

            rig.clock.advanceTo(9_999)
            assertNull(rig.device.ending)
            rig.clock.advanceTo(10_000)

            assertEquals(SessionFailure.Handshake(HandshakeFailureKind.DEADLINE), outcome.failure())
            assertEquals("aborted", rig.device.ending)
            assertNothingLeft(rig.attempt)
        }
    }

    @Test
    fun `an end of the peer in place of or inside the first record is reported as closed by the peer`() {
        roles.forEach { isDeviceResponder ->
            listOf(0, 3).forEach { sentBytes ->
                val rig = Rig(isDeviceResponder)
                val outcome = rig.start()
                rig.deliver(rig.turns())
                rig.peer.write(rig.firstRecordTurn()().copyOf(sentBytes))
                rig.peer.endOutput()

                assertEquals(SessionFailure.PeerClosed, outcome.failure())
                assertEquals("aborted", rig.device.ending)
                assertNothingLeft(rig.attempt)
            }
        }
    }

    @Test
    fun `close or the end of the phase during the last comparison of trust gives no result`() {
        roles.forEach { isDeviceResponder ->
            listOf(true, false).forEach { isClosing -> assertEndedInComparison(isDeviceResponder, isClosing) }
        }
    }

    @Test
    fun `a local deviceHello of another version than the preamble carries is refused at build`() {
        val rig = Rig(isDeviceResponder = true)
        val other = helloOf("Device", protocolVersion = 2)
        val responder =
            ConnectionResponder
                .builder()
                .attempt(rig.attempt)
                .trustView(rig.trustView)
                .localDeviceHello(other)
        val initiator =
            ConnectionInitiator
                .builder()
                .attempt(rig.attempt)
                .connectionIntent(ConnectionIntent.Control(null))
                .trustObservation(rig.observing(ExpectedPeer.Unverified))
                .localDeviceHello(other)

        assertFailsWith<IllegalArgumentException> { responder.build() }
        assertFailsWith<IllegalArgumentException> { initiator.build() }
    }

    private fun assertEndedInComparison(
        isDeviceResponder: Boolean,
        isClosing: Boolean,
    ) {
        val rig = Rig(isDeviceResponder)
        val outcome = rig.start()
        rig.deliver(rig.turns())
        rig.peer.awaitOtherSideWaiting()
        rig.trustView.onStandingOf = { fingerprint ->
            if (isClosing) rig.attempt.close() else rig.clock.moveWithoutWaking(10_000)
        }

        rig.deliver(listOf(rig.firstRecordTurn()))

        val missed = SessionFailure.Handshake(HandshakeFailureKind.DEADLINE)
        assertEquals(if (isClosing) SessionFailure.ClosedLocally else missed, outcome.failure())
        assertEquals("aborted", rig.device.ending)
        assertNothingLeft(rig.attempt)
    }

    @Test
    fun `no key pair is copied before the preamble and every copy is closed in every outcome`() {
        roles.forEach { isDeviceResponder ->
            val rig = Rig(isDeviceResponder)
            val outcome = rig.start()
            rig.peer.awaitOtherSideWaiting()
            assertTrue(rig.trustView.handedOutKeyPairs.isEmpty())
            rig.deliver(rig.wholeTurns())
            outcome.completed()
            assertWiped(rig.trustView.handedOutKeyPairs.single())

            listOf(true, false).forEach { isCancelled ->
                val failing = Rig(isDeviceResponder)
                val running = failing.start()
                failing.deliver(failing.turns().take(1))
                failing.peer.awaitOtherSideWaiting()
                if (isCancelled) running.cancel() else failing.peer.endOutput()

                if (isCancelled) {
                    assertFailsWith<CancellationException> { running.outcome() }
                } else {
                    assertEquals(SessionFailure.PeerClosed, running.failure())
                }
                assertWiped(failing.trustView.handedOutKeyPairs.single())
            }
        }
    }
}
