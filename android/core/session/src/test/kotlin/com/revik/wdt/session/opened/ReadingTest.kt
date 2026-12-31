package com.revik.wdt.session.opened

import com.revik.wdt.conformance.vectors.RecordVectorCase
import com.revik.wdt.conformance.vectors.ScenarioVectorCase
import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.record.DataSegment
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.sessionFailureOf
import java.io.IOException
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertIs

private val violation = SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION)

class ReadingTest : PipeGuardedTest() {
    @Test
    fun `every record vector without a manifest or a session kind is delivered or refused as listed`() {
        val cases = RecordVectorCase.load("records/records.json").cases
        val decided = cases.filter { case -> case.fields.optionalObject("context") == null }
        assertEquals(34, decided.size)

        decided.forEach { case ->
            val plaintext = case.fields.requireString("recordHex").hexToByteArray()
            val opened = OpenedRig()
            val emptyRecordFrame = byteArrayOf(0, 16) + ByteArray(16)

            opened.peer.write(if (plaintext.isEmpty()) emptyRecordFrame else opened.frameOfPlaintext(plaintext))
            opened.peer.endOutput()
            opened.assertReleased()
            val inbound = guarded { opened.collecting().await() }

            val delivered =
                inbound
                    .filterIsInstance<SessionInbound.Received>()
                    .map { item -> RecordCodec.encode(item.record).toHexString() }
            val isKeepalive = case.name == "a Ping" || case.name == "a Pong"
            val isHandedOn = case.expected == "valid" && !isKeepalive
            val ending = if (case.expected == "valid") SessionFailure.PeerClosed else violation
            assertEquals(if (isHandedOn) listOf(plaintext.toHexString()) else emptyList(), delivered, case.name)
            assertEquals(SessionInbound.Ended(ending), inbound.last(), case.name)
        }
    }

    @Test
    fun `counts the vector cases that wait for the binding, the trust check and the transfer engine`() {
        val contexts =
            RecordVectorCase
                .load("records/records.json")
                .cases
                .mapNotNull { case -> case.fields.optionalObject("context") }
        val ofASessionKind = contexts.count { context -> context.optionalString("sessionKind") != null }

        assertEquals(5 to 42, ofASessionKind to contexts.size - ofASessionKind)
        assertEquals(42, RecordVectorCase.load("records/stream-order.json").cases.size)
        assertEquals(60, ScenarioVectorCase.load("scenarios/trust.json").cases.size)
    }

    @Test
    fun `every frame length of the vectors is judged from the header`() {
        val cases = RecordVectorCase.load("records/frames.json").cases
        assertEquals(7, cases.size)

        cases.forEach { case ->
            val length = case.fields.requireInteger("frameLength").toInt()
            val opened = OpenedRig()
            val header = byteArrayOf((length ushr Byte.SIZE_BITS).toByte(), length.toByte())

            opened.peer.write(header + ByteArray(length))

            opened.assertEnded(violation)
            assertEquals(if (case.expected == "valid") 0 else length, opened.device.unreadCount, case.name)
        }
    }

    @Test
    fun `a data segment is handed on in the array of its frame, which no later frame touches`() {
        val opened = OpenedRig()
        val payloads = listOf(byteArrayOf(1, 2, 3), byteArrayOf(4, 5, 6))
        val frames =
            payloads.map { payload ->
                val segment =
                    DataSegment
                        .builder()
                        .entryIndex(0)
                        .chunkIndex(0)
                        .segmentOffset(0)
                        .payload(payload)
                        .build()
                opened.frameOf(segment)
            }

        frames.forEach { frame -> opened.peer.write(frame) }
        opened.peer.endOutput()
        opened.assertReleased()
        val inbound = guarded { opened.collecting().await() }

        val received =
            inbound
                .filterIsInstance<SessionInbound.Received>()
                .map { item -> assertIs<DataSegment>(item.record) }
        assertEquals(frames.map { frame -> frame.size - 2 }, received.map { segment -> segment.payloadArray.size })
        received.zip(payloads).forEach { (segment, payload) ->
            val end = segment.payloadOffset + segment.payloadLength
            assertContentEquals(payload, segment.payloadArray.copyOfRange(segment.payloadOffset, end))
        }
    }

    @Test
    fun `a tampered frame ends the session and nothing after that frame is processed`() {
        val opened = OpenedRig()
        val tampered = opened.frameOf(numbered(1))
        tampered[tampered.lastIndex]++

        opened.peer.write(tampered + opened.frameOf(numbered(2)))

        opened.assertReleased()
        assertEquals(listOf(violation.toString()), opened.received())
    }

    @Test
    fun `any throwable of a cipher ends the session after one try`() {
        var tries = 0
        val thrown = AssertionError("secret")
        val opened =
            OpenedRig { builder ->
                builder.decrypt { frame ->
                    tries++
                    throw thrown
                }
            }

        opened.peerSendsNumbered(1, 2)

        opened.assertEnded(SessionFailure.Unexpected(thrown))
        assertEquals(1, tries)
        assertEquals("Unexpected(cause=AssertionError)", SessionFailure.Unexpected(thrown).toString())
        val failedConnection = SessionFailure.ConnectionFailed(IOException("secret"))
        assertEquals("ConnectionFailed(cause=IOException)", failedConnection.toString())
    }

    @Test
    fun `a connection that fails while being read ends the session with that cause`() {
        val opened = OpenedRig()
        opened.awaitReaderWaiting()
        val failure = IOException("reset")
        opened.device.readFailure = failure

        opened.peerSendsNumbered(1)

        opened.assertEnded(SessionFailure.ConnectionFailed(failure))
    }

    @Test
    fun `an exhausted, disabled or failed transport cipher is a protocol violation`() {
        listOf(
            CryptoFailure.NONCE_EXHAUSTED,
            CryptoFailure.TRANSPORT_CIPHER_DISABLED,
            CryptoFailure.TRANSPORT_DECRYPTION_FAILED,
        ).forEach { failure -> assertEquals(violation, sessionFailureOf(failure), failure.name) }
    }
}
