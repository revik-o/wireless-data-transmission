package com.revik.wdt.protocol.intent

import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class ConnectionIntentEncoderTest {
    private val identifier = requireNotNull(TransferIdentifier.parse("6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"))

    @Test
    fun `writes each intent with exactly its members`() {
        val token = PairingToken.parse("JBSWY3DPEHPK3PXPJBSWY3DPEE")
        val expectedPayloads =
            mapOf(
                ConnectionIntent.Control(null) to """{"connectionPurpose":"control"}""",
                ConnectionIntent.Control(token) to
                    """{"connectionPurpose":"control","pairingToken":"JBSWY3DPEHPK3PXPJBSWY3DPEE"}""",
                ConnectionIntent.TransferData(identifier, 3) to
                    """{"connectionPurpose":"transferData",""" +
                    """"transferIdentifier":"${identifier.text}","streamIndex":3}""",
                ConnectionIntent.Presence to """{"connectionPurpose":"presence"}""",
            )

        expectedPayloads.forEach { (intent, expectedPayload) ->
            assertEquals(expectedPayload, ConnectionIntentEncoder.encode(intent).decodeToString())
        }
    }

    @Test
    fun `refuses a stream index outside the data streams`() {
        listOf(0, 4).forEach { streamIndex ->
            assertFailsWith<EncodingException> {
                ConnectionIntentEncoder.encode(ConnectionIntent.TransferData(identifier, streamIndex))
            }
        }
    }
}
