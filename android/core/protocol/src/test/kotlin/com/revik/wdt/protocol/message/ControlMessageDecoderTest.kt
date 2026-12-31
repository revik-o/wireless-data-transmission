package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.allocatedBytesBy
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertIs
import kotlin.test.assertNull
import kotlin.test.assertTrue

class ControlMessageDecoderTest {
    @Test
    fun `takes a deviceHello from either side or an error from the responder as the first record`() {
        val hello = deviceHelloBody().encodeToByteArray()
        val refusal = body("error", """"code":"untrustedPeer"""").encodeToByteArray()
        val malformedRefusal = body("error", """"code":"nonsense"""").encodeToByteArray()
        val lexicallyBrokenRefusal = body("error", """"code":"untrustedPeer","extra":1e999""").encodeToByteArray()

        assertIs<FirstRecord.Hello>(ControlMessageDecoder.decodeFirstRecord(hello, isFromResponder = false))
        assertIs<FirstRecord.Hello>(ControlMessageDecoder.decodeFirstRecord(hello, isFromResponder = true))
        val first = ControlMessageDecoder.decodeFirstRecord(refusal, isFromResponder = true)
        val replaced = ControlMessageDecoder.decodeFirstRecord(malformedRefusal, isFromResponder = true)

        assertEquals(ErrorCode.UNTRUSTED_PEER, assertIs<FirstRecord.Refused>(first).error.code)
        assertEquals(ErrorCode.INTERNAL_ERROR, assertIs<FirstRecord.Refused>(replaced).error.code)
        val broken = ControlMessageDecoder.decodeFirstRecord(lexicallyBrokenRefusal, isFromResponder = true)
        assertEquals(ErrorCode.INTERNAL_ERROR, assertIs<FirstRecord.Refused>(broken).error.code)
    }

    @Test
    fun `decodes the body in a range of a larger array and refuses a range outside the array`() {
        val message = body("error", """"code":"untrustedPeer"""").encodeToByteArray()
        val foreign = byteArrayOf('{'.code.toByte(), -1)
        val buffer = foreign + message + foreign

        val received = ControlMessageDecoder.decode(buffer, foreign.size, message.size)

        val decoded = assertIs<ErrorMessage>(assertIs<ReceivedControlMessage.Valid>(received).message)
        assertEquals(ErrorCode.UNTRUSTED_PEER, decoded.code)
        listOf(-1 to 2, 0 to buffer.size + 1, buffer.size to 2, 0 to -1).forEach { (offset, length) ->
            assertFailsWith<IndexOutOfBoundsException> { ControlMessageDecoder.decode(buffer, offset, length) }
        }
    }

    @Test
    fun `limits a first record of either message to 4096 bytes`() {
        val hello = deviceHelloBody()
        val refusal = body("error", """"code":"untrustedPeer"""")

        assertIs<FirstRecord.Hello>(firstFromResponder(padded(hello, byteCount = 4_096)))
        assertIs<FirstRecord.Refused>(firstFromResponder(padded(refusal, byteCount = 4_096)))
        assertViolation { firstFromResponder(padded(hello, byteCount = 4_097)) }
        assertViolation { firstFromResponder(padded(refusal, byteCount = 4_097)) }
    }

    @Test
    fun `refuses an oversized first record before any parsing`() {
        val members = List(20_000) { "{}" }.joinToString(",")
        val oversized = body("error", """"code":"busy","padding":[$members]""").encodeToByteArray()

        val allocatedBytes =
            allocatedBytesBy {
                assertViolation { ControlMessageDecoder.decodeFirstRecord(oversized, isFromResponder = true) }
            }

        assertTrue(allocatedBytes < 1_048_576, "allocated $allocatedBytes bytes")
    }

    @Test
    fun `keeps the type and the identifier of a message that breaks a member rule`() {
        val identifierMember = """"transferIdentifier":"$SAMPLE_IDENTIFIER""""
        val unknownCode = body("error", """"code":"nonsense"""", identifierMember)
        val unknownVisibility = body("presenceStatus", """"visibility":"nobody"""", identifierMember)

        val error = assertIs<ReceivedControlMessage.Malformed>(decode(unknownCode))
        val presence = assertIs<ReceivedControlMessage.Malformed>(decode(unknownVisibility))

        assertEquals(ControlMessageType.ERROR, error.type)
        assertEquals(SAMPLE_IDENTIFIER, error.transferIdentifier?.text)
        assertEquals(SAMPLE_IDENTIFIER, error.handledAsError?.transferIdentifier?.text)
        assertEquals(ErrorCode.INTERNAL_ERROR, error.handledAsError?.code)
        assertEquals(ControlMessageType.PRESENCE_STATUS, presence.type)
        assertEquals(SAMPLE_IDENTIFIER, presence.transferIdentifier?.text)
        assertNull(presence.handledAsError)
    }

    @Test
    fun `ends the session for any other first record`() {
        listOf(
            body("error", """"code":"untrustedPeer""""),
            body("pairingRequest"),
            body("transferContinue"),
            body("futureMessage"),
            deviceHelloBody(protocolVersion = "0"),
        ).forEach { text ->
            assertViolation { ControlMessageDecoder.decodeFirstRecord(text.encodeToByteArray(), false) }
        }
    }

    @Test
    fun `takes a later deviceHello above 4096 bytes as an ordinary message`() {
        val received = decode(padded(deviceHelloBody(), byteCount = 4_097))

        assertIs<DeviceHello>(assertIs<ReceivedControlMessage.Valid>(received).message)
    }

    @Test
    fun `takes type and enumeration names only in their exact letter case`() {
        assertIs<ReceivedControlMessage.UnsupportedType>(decode(body("Error", """"code":"busy"""")))
        assertIs<ReceivedControlMessage.Malformed>(decode(body("error", """"code":"Busy"""")))
    }

    @Test
    fun `ends the session for a body above the control limit`() {
        val prefix = """{"type":"pairingRequest","padding":""""
        val atLimit = prefix + "p".repeat(65_518 - prefix.length - 2) + """"}"""

        assertIs<ReceivedControlMessage.Valid>(ControlMessageDecoder.decode(atLimit.encodeToByteArray()))
        assertViolation { ControlMessageDecoder.decode("$atLimit ".encodeToByteArray()) }
    }

    private fun decode(text: String) = ControlMessageDecoder.decode(text.encodeToByteArray())

    private fun firstFromResponder(text: String) =
        ControlMessageDecoder.decodeFirstRecord(text.encodeToByteArray(), isFromResponder = true)

    private fun padded(
        text: String,
        byteCount: Int,
    ): String {
        val prefix = text.dropLast(1) + ""","padding":""""
        val padded = prefix + "p".repeat(byteCount - prefix.length - 2) + """"}"""
        assertEquals(byteCount, padded.encodeToByteArray().size)
        return padded
    }

    private fun assertViolation(action: () -> Unit) {
        val exception = assertFailsWith<ProtocolException> { action() }

        assertEquals(ProtocolFailure.PROTOCOL_VIOLATION, exception.failure)
    }
}
