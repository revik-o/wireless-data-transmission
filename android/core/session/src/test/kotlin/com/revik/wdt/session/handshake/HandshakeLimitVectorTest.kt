package com.revik.wdt.session.handshake

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.NoiseVectorCase
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionFailure
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertNull

class HandshakeLimitVectorTest : PipeGuardedTest() {
    private val cases =
        NoiseVectorCase
            .load("noise/handshake-limits.json")
            .cases
            .map { vectorCase -> vectorCase.fields }
            .groupBy { case -> case.requireString("kind") }

    @Test
    fun `counts the cases that are played here and those that are played or wait elsewhere`() {
        val playedHere = mapOf("preamble" to 23, "handshakeFrameLength" to 13)
        val playedInCrypto = mapOf("tamperedMessage" to 16)
        val playedWithTheFirstRecord = mapOf("deadline" to 19, "deviceHelloVersion" to 3)

        val all = playedHere + playedInCrypto + playedWithTheFirstRecord
        assertEquals(all, cases.mapValues { entry -> entry.value.size })
        assertEquals(74, all.values.sum())
    }

    @Test
    fun `every preamble case ends as the vector says`() {
        cases.getValue("preamble").forEach { case -> assertPreamble(case) }
    }

    @Test
    fun `every frame length is judged from the header before the body is read`() {
        cases.getValue("handshakeFrameLength").forEach { case -> assertFrameLength(case) }
    }

    @Test
    fun `every deadline case ends as the vector says and at its instant`() {
        cases.getValue("deadline").forEach { case -> assertDeadline(case) }
    }

    @Test
    fun `the protocol version of a deviceHello must be the selected one`() {
        cases.getValue("deviceHelloVersion").forEach { case ->
            listOf(false, true).forEach { isDeviceResponder -> assertVersion(case, isDeviceResponder) }
        }
    }

    private fun assertDeadline(case: JsonObject) {
        val name = case.requireString("name")
        val rig = Rig(isDeviceResponder = case.requireString("reader") == "responder")
        val isValid = case.requireString("expected") == "valid"
        val failsAt = if (isValid) Long.MAX_VALUE else case.requireInteger("failsAtMilliseconds")
        val outcome = rig.start()
        val items = case.requireObjects("items").zip(rig.wholeTurns())

        val isAllSent = items.all { (item, turn) -> isSentBefore(failsAt, rig, item, turn) }

        assertEquals(isValid, isAllSent, name)
        if (isValid) {
            outcome.completed()
        } else {
            rig.clock.advanceTo(failsAt - 1)
            assertNull(rig.device.ending, name)
            rig.clock.advanceTo(failsAt)
            assertEquals("aborted", rig.device.awaitEnding(), name)
            assertEquals(SessionFailure.Handshake(HandshakeFailureKind.DEADLINE), outcome.failure(), name)
        }
    }

    private fun isSentBefore(
        failsAt: Long,
        rig: Rig,
        item: JsonObject,
        turn: () -> ByteArray,
    ): Boolean {
        val interval = item.requireInteger("byteIntervalMilliseconds")
        val firstAt = item.requireInteger("firstByteAtMilliseconds")
        val pieceCount = if (interval == 0L) 1 else item.requireInteger("byteCount").toInt()
        var frame = ByteArray(0)
        return (0 until pieceCount).all { index ->
            val time = firstAt + index * interval
            rig.peer.awaitOtherSideWaiting()
            val isInTime = time < failsAt
            if (isInTime) {
                if (index == 0) frame = turn()
                if (interval != 0L) assertEquals(pieceCount, frame.size, item.requireString("item"))
                rig.clock.advanceTo(time)
                rig.peer.write(if (interval == 0L) frame else byteArrayOf(frame[index]))
            }
            isInTime
        }
    }

    private fun assertVersion(
        case: JsonObject,
        isDeviceResponder: Boolean,
    ) {
        val name = case.requireString("name")
        assertEquals(1L, case.requireInteger("selectedVersion"), name)
        val rig = Rig(isDeviceResponder)
        val outcome = rig.start()
        val record = byteArrayOf(1) + case.requireString("deviceHelloJson").encodeToByteArray()
        rig.deliver(rig.turns() + rig.firstRecordTurn(record))

        if (case.requireString("expected") == "valid") {
            assertEquals(1, outcome.completed().remoteDeviceHello.protocolVersion, name)
        } else {
            assertEquals("protocolViolation", case.requireString("expected"), name)
            val violation = SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION)
            assertEquals(violation, outcome.failure(), name)
            assertEquals("aborted", rig.device.ending, name)
        }
    }

    private fun assertPreamble(case: JsonObject) {
        val name = case.requireString("name")
        val rig = Rig(isDeviceResponder = case.requireString("reader") == "responder")
        rig.peer.write(bytesOf(case.requireString("receivedHex")))
        rig.peer.endOutput()

        val observed = nameOf(rig.start().failure())

        assertEquals(case.requireString("expected"), observed, name)
        if (rig.isDeviceResponder) {
            val expectedAnswer = case.optionalString("answerHex").orEmpty()
            assertContentEquals(bytesOf(expectedAnswer), rig.readFromDevice(rig.peer.unreadCount), name)
        } else {
            val sentLength = if (observed == "valid") okPreamble.size + FIRST_FRAME_BYTES else okPreamble.size
            assertEquals(sentLength, rig.peer.unreadCount, name)
        }
    }

    private fun assertFrameLength(case: JsonObject) {
        val name = case.requireString("name")
        val number = case.requireInteger("messageNumber").toInt()
        val length = case.requireInteger("frameLength").toInt()
        val rig = Rig(isDeviceResponder = case.requireString("reader") == "responder")
        val outcome = rig.start()
        rig.deliver(rig.turns().take(if (number == 3) 2 else 1))
        rig.peer.write(byteArrayOf((length ushr Byte.SIZE_BITS).toByte(), length.toByte()) + ByteArray(length))
        rig.peer.endOutput()

        if (case.requireString("expected") == "valid") {
            val kind = if (number == 3) HandshakeFailureKind.DECRYPTION_FAILED else HandshakeFailureKind.LOW_ORDER_KEY
            assertEquals(SessionFailure.Handshake(kind), outcome.failure(), name)
            assertEquals(0, rig.device.unreadCount, name)
        } else {
            val expected = SessionFailure.Handshake(HandshakeFailureKind.MESSAGE_LENGTH)
            assertEquals(expected, outcome.failure(), name)
            assertEquals(length, rig.device.unreadCount, name)
        }
    }

    private fun nameOf(failure: SessionFailure): String =
        when (failure) {
            is SessionFailure.Handshake -> failure.kind.wireName
            SessionFailure.VersionUnsupported -> "versionUnsupported"
            SessionFailure.PeerBusy -> "busy"
            SessionFailure.PeerClosed -> "valid"
            else -> failure.toString()
        }

    private fun bytesOf(text: String): ByteArray = text.chunked(2).map { pair -> pair.toInt(16).toByte() }.toByteArray()

    private companion object {
        const val FIRST_FRAME_BYTES = 34
    }
}
