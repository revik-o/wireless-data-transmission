package com.revik.wdt.protocol.message

import kotlin.test.Test
import kotlin.test.assertEquals

class ControlMessageRulesTest {
    @Test
    fun `accepts member values at the edges of their rules`() {
        val bodies =
            listOf(
                deviceHelloBody(protocolVersion = "255"),
                deviceHelloBody(deviceName = quoted("\uD83D\uDE00".repeat(64))),
                deviceHelloBody(operatingSystemVersion = quoted("é".repeat(32))),
                deviceHelloBody(applicationVersion = quoted("2.0.0-0.a-1+001")),
                deviceHelloBody(capabilities = """["${"a".repeat(64)}","a1B"]"""),
                callStateBody(""""contactPhotoJpegBase64":"ab+/AA==""""),
                callStateBody(""""contactPhotoJpegBase64":"abcdefg=""""),
                callStateBody(""""phoneNumber":${quoted("é".repeat(128))}"""),
            )

        assertEquals(emptyList(), bodies.filterNot { text -> decode(text) is ReceivedControlMessage.Valid })
    }

    @Test
    fun `keeps every member value from decoding to encoding`() {
        canonicalBodies.forEach { text ->
            val received = decode(text) as ReceivedControlMessage.Valid
            assertEquals(text, ControlMessageEncoder.encode(received.message).decodeToString())
        }
    }

    @Test
    fun `answers each broken deviceHello rule as malformed`() {
        assertAllMalformed(
            listOf(
                deviceHelloBody(deviceName = null),
                deviceHelloBody(deviceName = quoted("")),
                deviceHelloBody(deviceName = quoted("a".repeat(65))),
                deviceHelloBody(operatingSystemVersion = quoted("")),
                deviceHelloBody(operatingSystemVersion = quoted("é".repeat(33))),
                deviceHelloBody(applicationVersion = quoted("2.0")),
                deviceHelloBody(applicationVersion = quoted("2.0.0-01")),
                deviceHelloBody(applicationVersion = quoted("2.0.0+" + "a".repeat(59))),
                deviceHelloBody(protocolVersion = "256"),
                deviceHelloBody(capabilities = """[""]"""),
                deviceHelloBody(capabilities = """["a-b"]"""),
                deviceHelloBody(capabilities = "[1]"),
                deviceHelloBody(capabilities = quoted("transfer")),
            ),
        )
    }

    @Test
    fun `answers each broken call state rule as malformed`() {
        assertAllMalformed(
            listOf(
                callStateBody(""""contactPhotoJpegBase64":"""""),
                callStateBody(""""contactPhotoJpegBase64":${quoted("A".repeat(43_696))}"""),
                callStateBody(""""contactPhotoJpegBase64":"AAAAAA""""),
                callStateBody(""""contactPhotoJpegBase64":"A===""""),
                callStateBody(""""contactPhotoJpegBase64":"AA=A""""),
                callStateBody(""""contactPhotoJpegBase64":"AA-_""""),
                callStateBody(""""phoneNumber":"""""),
                callStateBody(""""phoneNumber":${quoted("é".repeat(129))}"""),
                callStateBody(""""phoneNumber":5"""),
                body("callStateChanged", """"callIdentifier":"$SAMPLE_IDENTIFIER","callState":"held""""),
            ),
        )
    }

    @Test
    fun `answers other broken member rules as malformed`() {
        assertAllMalformed(
            listOf(
                body("presenceStatus", """"visibility":"hidden","charging":"true""""),
                body("presenceStatus", """"visibility":"hidden","batteryPercent":"5""""),
                body("callCommandResult", callMembers(""""outcome":"done","detail":""""")),
                body("callCommandResult", callMembers(""""outcome":"done","detail":${quoted("d".repeat(1_025))}""")),
                body("phoneAlertState", """"callEventsShared":true,"messageEventsShared":true"""),
                phoneMessageBody(""""contactDisplayName":${quoted("n".repeat(257))}"""),
                body("error", """"code":"busy","transferIdentifier":"abc""""),
            ),
        )
    }

    private fun assertAllMalformed(bodies: List<String>) =
        assertEquals(emptyList(), bodies.filterNot { text -> decode(text) is ReceivedControlMessage.Malformed })

    private fun decode(text: String) = ControlMessageDecoder.decode(text.encodeToByteArray())

    private fun callMembers(extraMembers: String) =
        """"callIdentifier":"$SAMPLE_IDENTIFIER","command":"answer",$extraMembers"""

    private fun phoneMessageBody(extraMembers: String) =
        body(
            "phoneMessage",
            """"messageIdentifier":"$SAMPLE_IDENTIFIER","senderAddress":"1","messageText":""""",
            """"textTruncated":false,"receivedAtEpochMilliseconds":1""",
            extraMembers,
        )
}
