package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.network.DeviceVisibility
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotEquals

class ControlMessageEncoderTest {
    private val identifier = requireNotNull(UniqueIdentifier.parse(SAMPLE_IDENTIFIER))

    @Test
    fun `writes compact JSON with no escape beyond the required ones`() {
        val escaped = charArrayOf('"', '\\', '/', '\b', '\u000C', '\n', '\r', '\t', '\u0001', '\u001F')
        val detail = escaped.concatToString() + "é😀"

        val written = ControlMessageEncoder.encode(errorWith(detail)).decodeToString()

        assertEquals(
            """{"type":"error","code":"busy","detail":"\"\\/\b\f\n\r\t\u0001\u001fé😀"}""",
            written,
        )
        val received = ControlMessageDecoder.decode(written.encodeToByteArray()) as ReceivedControlMessage.Valid
        assertEquals(detail, (received.message as ErrorMessage).detail)
    }

    @Test
    fun `refuses a message that breaks a rule on the wire`() {
        val messages =
            listOf(
                errorWith(""),
                errorWith("d".repeat(1_025)),
                errorWith("lone \uD800 surrogate"),
                errorWith("lone \uDC00 surrogate"),
                command(CallCommandName.ANSWER, "text"),
                command(CallCommandName.REPLY_WITH_MESSAGE, null),
                PresenceStatus
                    .builder()
                    .visibility(DeviceVisibility.HIDDEN)
                    .batteryPercent(101)
                    .build(),
                phoneMessage(text = "text", receivedAt = -1),
                phoneMessage(text = "\u0001".repeat(16_384), receivedAt = 1),
            )

        messages.forEach { message ->
            assertFailsWith<EncodingException> { ControlMessageEncoder.encode(message) }
        }
    }

    @Test
    fun `tells messages apart by their type and every member`() {
        assertEquals(errorWith("same"), errorWith("same"))
        assertEquals(errorWith("same").hashCode(), errorWith("same").hashCode())
        assertNotEquals(errorWith("one"), errorWith("other"))
        assertNotEquals<ControlMessage>(PairingConfirmation(true), PhoneAlertSubscription(true))
        assertContentEquals(
            """{"type":"pairingResult","trusted":false,"failureReason":"busy"}""".encodeToByteArray(),
            ControlMessageEncoder.encode(PairingResult(PairingFailureReason.BUSY)),
        )
    }

    private fun errorWith(detail: String) =
        ErrorMessage
            .builder()
            .code(ErrorCode.BUSY)
            .detail(detail)
            .build()

    private fun command(
        name: CallCommandName,
        messageText: String?,
    ) = CallCommand
        .builder()
        .callIdentifier(identifier)
        .command(name)
        .messageText(messageText)
        .build()

    private fun phoneMessage(
        text: String,
        receivedAt: Long,
    ) = PhoneMessage
        .builder()
        .messageIdentifier(identifier)
        .senderAddress("1")
        .messageText(text)
        .isTextTruncated(false)
        .receivedAtEpochMilliseconds(receivedAt)
        .build()
}
