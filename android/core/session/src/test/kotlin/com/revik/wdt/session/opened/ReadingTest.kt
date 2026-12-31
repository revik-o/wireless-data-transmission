package com.revik.wdt.session.opened

import com.revik.wdt.conformance.vectors.RecordVectorCase
import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.crypto.ReceivingCipher
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.record.DataSegment
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.sessionFailureOf
import com.revik.wdt.session.trust.PeerStanding
import com.sun.management.ThreadMXBean
import java.io.IOException
import java.lang.management.ManagementFactory
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlin.test.assertTrue

private val violation = SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION)

class ReadingTest : PipeGuardedTest() {
    @Test
    fun `every record vector without a manifest is delivered, answered or refused on its kind of session`() {
        val cases = RecordVectorCase.load("records/records.json").cases
        val decided =
            cases.filter { case ->
                val context = case.fields.optionalObject("context")
                context == null || context.optionalString("sessionKind") != null
            }
        assertEquals(39, decided.size)

        decided.forEach(::playRecord)
    }

    private fun playRecord(case: RecordVectorCase) {
        val plaintext = case.fields.requireString("recordHex").hexToByteArray()
        val opened = rigFor(case.fields.optionalObject("context")?.optionalString("sessionKind"))
        val emptyRecordFrame = byteArrayOf(0, 16) + ByteArray(16)
        val isShortestBody = case.name == "a control message record of 2 bytes, the shortest body"
        val isValid = case.expected == "valid" && !isShortestBody

        opened.peer.write(if (plaintext.isEmpty()) emptyRecordFrame else opened.frameOfPlaintext(plaintext))
        if (isValid && plaintext.firstOrNull() == 1.toByte()) {
            assertEquals(ErrorCode.UNEXPECTED_MESSAGE, opened.peerReadsError().code)
        }
        opened.peer.endOutput()
        opened.assertReleased()
        val inbound = guarded { opened.collecting().await() }

        val delivered =
            inbound
                .filterIsInstance<SessionInbound.Chunk>()
                .map { item -> RecordCodec.encode(item.record).toHexString() }
        val isChunk = plaintext.firstOrNull() == 2.toByte() || plaintext.firstOrNull() == 3.toByte()
        val ending = if (isValid) SessionFailure.PeerClosed else violation
        assertEquals(if (isValid && isChunk) listOf(plaintext.toHexString()) else emptyList(), delivered, case.name)
        assertEquals(SessionInbound.Ended(ending), inbound.last(), case.name)
        assertEquals(delivered.size + 1, inbound.size, case.name)
    }

    private fun rigFor(sessionKind: String?) =
        when (sessionKind) {
            "presence" -> arranged(PeerStanding.TRUSTED_BY_PAIRING, ConnectionIntent.Presence)
            "withoutTransfer" -> OpenedRig()
            else -> acceptedRig(ConnectionIntent.TransferData(transferIdentifier, 1))
        }

    @Test
    fun `counts the vector cases that wait for the transfer engine`() {
        val contexts =
            RecordVectorCase
                .load("records/records.json")
                .cases
                .mapNotNull { case -> case.fields.optionalObject("context") }

        assertEquals(42, contexts.count { context -> context.optionalString("sessionKind") == null })
        assertEquals(42, RecordVectorCase.load("records/stream-order.json").cases.size)
    }

    @Test
    fun `a control message is decoded in the array of its frame, without a second array of its size`() {
        val marks = mutableListOf<Long>()
        var cipher: ReceivingCipher? = null
        val opened =
            OpenedRig { builder ->
                builder.decrypt { frame ->
                    marks.add(allocatedBytes())
                    requireNotNull(cipher).decryptInPlace(frame, 0, frame.size)
                }
            }
        cipher = opened.handshake.ciphers.receivingCipher
        val body = """{"type":"error","code":"internalError"}""".padEnd(65_000)

        repeat(2) { opened.peerSendsJson(body) }
        opened.peerSends(Record.Ping)
        opened.peerReads()

        val allocated = marks[2] - marks[1]
        assertTrue(allocated < 3 * body.length + 40_000, "allocated $allocated bytes")
        opened.session.close()
        opened.assertReleased()
    }

    private fun allocatedBytes() = (ManagementFactory.getThreadMXBean() as ThreadMXBean).currentThreadAllocatedBytes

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
        val opened = acceptedRig(ConnectionIntent.TransferData(transferIdentifier, 1))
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
                .filterIsInstance<SessionInbound.Chunk>()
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

    @Test
    fun `a control record shorter than the shortest object ends the session`() {
        val opened = OpenedRig()

        opened.peerSendsJson("{")

        opened.assertEnded(SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION))
    }
}
