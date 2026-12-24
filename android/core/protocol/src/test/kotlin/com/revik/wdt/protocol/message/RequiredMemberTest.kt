package com.revik.wdt.protocol.message

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs

class RequiredMemberTest {
    private val identifier = quoted(SAMPLE_IDENTIFIER)

    private val requiredMembersByMessage =
        listOf(
            "error" to mapOf("code" to quoted("busy")),
            "deviceHello" to
                mapOf(
                    "deviceName" to quoted("Vector"),
                    "deviceKind" to quoted("tablet"),
                    "platform" to quoted("linux"),
                    "operatingSystemVersion" to quoted("13"),
                    "applicationVersion" to quoted("2.0.0"),
                    "protocolVersion" to "1",
                    "capabilities" to """["transfer"]""",
                    "maximumParallelStreams" to "4",
                ),
            "capabilitiesUpdate" to mapOf("capabilities" to """["transfer"]"""),
            "pairingConfirmation" to mapOf("sasConfirmed" to "true"),
            "pairingResult" to mapOf("trusted" to "true"),
            "pairingResult" to mapOf("trusted" to "false", "failureReason" to quoted("busy")),
            "presenceStatus" to mapOf("visibility" to quoted("hidden")),
            "callCommand" to mapOf("callIdentifier" to identifier, "command" to quoted("decline")),
            "callCommand" to
                mapOf(
                    "callIdentifier" to identifier,
                    "command" to quoted("replyWithMessage"),
                    "messageText" to quoted("later"),
                ),
            "callCommandResult" to
                mapOf("callIdentifier" to identifier, "command" to quoted("decline"), "outcome" to quoted("failed")),
            "callStateChanged" to
                mapOf(
                    "callIdentifier" to identifier,
                    "callState" to quoted("held"),
                    "startedAtEpochMilliseconds" to "7",
                ),
            "phoneAlertSubscription" to mapOf("enabled" to "true"),
            "phoneAlertState" to
                mapOf(
                    "callEventsShared" to "true",
                    "messageEventsShared" to "true",
                    "callCommandsAllowed" to """["decline"]""",
                ),
            "phoneAlertAcknowledgement" to mapOf("alertIdentifier" to identifier),
            "phoneMessage" to
                mapOf(
                    "messageIdentifier" to identifier,
                    "senderAddress" to quoted("Bank"),
                    "messageText" to quoted("text"),
                    "textTruncated" to "true",
                    "receivedAtEpochMilliseconds" to "7",
                ),
        )

    @Test
    fun `answers a message without one of its required members as malformed`() {
        val accepted =
            requiredMembersByMessage.flatMap { (type, members) ->
                assertIs<ReceivedControlMessage.Valid>(decode(type, members), type)
                members.keys
                    .filterNot { name -> decode(type, members - name) is ReceivedControlMessage.Malformed }
                    .map { name -> "$type without $name" }
            }

        assertEquals(emptyList(), accepted)
    }

    private fun decode(
        type: String,
        members: Map<String, String>,
    ): ReceivedControlMessage {
        val written = members.map { member -> """"${member.key}":${member.value}""" }
        return ControlMessageDecoder.decode(body(type, *written.toTypedArray()).encodeToByteArray())
    }
}
