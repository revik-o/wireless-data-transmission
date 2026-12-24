package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.UniqueIdentifier
import kotlin.test.Test
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse

class MessageRedactionTest {
    private val secrets = listOf("+15551230100", "Secret Contact", "Secret Text", "JBSWY3DPEHPK3PXPJBSWY3DPEE")
    private val identifier = requireNotNull(UniqueIdentifier.parse(SAMPLE_IDENTIFIER))

    @Test
    fun `never shows personal data or tokens in the text of a message or a result`() {
        val malformedBody = callStateBody(""""phoneNumber":"${secrets[0]}","contactDisplayName":5""")

        assertHidden(
            listOf(
                call().toString(),
                oversizedMessage().toString(),
                PairingRequest(PairingToken.parse(secrets[3])).toString(),
                ControlMessageDecoder.decode(malformedBody.encodeToByteArray()).toString(),
            ),
        )
    }

    @Test
    fun `never shows personal data in exceptions`() {
        val brokenBody = """{"type":"phoneMessage","messageText":"${secrets[2]}""""

        val refusedEncoding = assertFailsWith<EncodingException> { ControlMessageEncoder.encode(oversizedMessage()) }
        val refusedDecoding =
            assertFailsWith<ProtocolException> { ControlMessageDecoder.decode(brokenBody.encodeToByteArray()) }

        assertHidden(listOf(refusedEncoding.stackTraceToString(), refusedDecoding.stackTraceToString()))
    }

    private fun assertHidden(shownTexts: List<String>) =
        shownTexts.forEach { shown -> secrets.forEach { secret -> assertFalse(secret in shown) } }

    private fun call() =
        CallStateChanged
            .builder()
            .callIdentifier(identifier)
            .callState(CallState.RINGING)
            .phoneNumber(secrets[0])
            .contactDisplayName(secrets[1])
            .startedAtEpochMilliseconds(1)
            .build()

    private fun oversizedMessage() =
        PhoneMessage
            .builder()
            .messageIdentifier(identifier)
            .senderAddress(secrets[0])
            .contactDisplayName(secrets[1])
            .messageText(secrets[2].repeat(2_000))
            .isTextTruncated(true)
            .receivedAtEpochMilliseconds(1)
            .build()
}
