package com.revik.wdt.session.handshake

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.NoiseVectorCase
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionFailure
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals

class HandshakeLimitVectorTest {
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
        val waitingForTheFirstRecord = mapOf("deadline" to 19, "deviceHelloVersion" to 3)

        assertEquals(
            playedHere + playedInCrypto + waitingForTheFirstRecord,
            cases.mapValues { entry -> entry.value.size },
        )
    }

    @Test
    fun `every preamble case ends as the vector says`() {
        cases.getValue("preamble").forEach { case -> assertPreamble(case) }
    }

    @Test
    fun `every frame length is judged from the header before the body is read`() {
        cases.getValue("handshakeFrameLength").forEach { case -> assertFrameLength(case) }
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
