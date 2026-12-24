package com.revik.wdt.protocol

import com.revik.wdt.conformance.suites.ProtocolVectorSuites
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ControlMessageType
import com.revik.wdt.protocol.message.ReceivedControlMessage
import kotlin.test.Test
import kotlin.test.assertEquals

class ProtocolVectorConformanceTest {
    private val reports = ProtocolVectorSuites.run()

    @Test
    fun `every judged case of the protocol vector files passes`() {
        val counts = reports.associate { report -> report.relativePath to report.passedCount }

        assertEquals(emptyList(), reports.flatMap { report -> report.failures })
        assertEquals(expectedCaseCounts, counts)
    }

    @Test
    fun `only cases that need members of a type not yet decoded stay unjudged`() {
        val counts =
            reports
                .filter { report -> report.unjudged.isNotEmpty() }
                .associate { report -> report.relativePath to report.unjudged.size }

        assertEquals(expectedUnjudgedCounts, counts)
        assertEquals(expectedUnjudgedCases, reports.flatMap { report -> report.unjudged })
    }

    @Test
    fun `the listed types are exactly the known types without a decoder`() {
        val notImplemented =
            ControlMessageType.entries
                .map { type -> type.wireName }
                .filter { wireName ->
                    val body = """{"type":"$wireName"}""".encodeToByteArray()
                    ControlMessageDecoder.decode(body) is ReceivedControlMessage.NotImplemented
                }

        assertEquals(32, ControlMessageType.entries.size)
        assertEquals(ProtocolVectorSuites.typesNotYetDecoded.toSet(), notImplemented.toSet())
    }

    private val expectedUnjudgedCounts =
        mapOf(
            "messages/json-rules.json" to 3,
            "messages/common.json" to 1,
        )

    private val expectedUnjudgedCases =
        listOf(
            "json-rules.json: rule 24: object as an enum value" to "chunkRejection",
            "json-rules.json: rule 24: array as an enum value" to "chunkRejection",
            "json-rules.json: rule 25: array where a nested object belongs" to "chunkAcknowledgementBatch",
            "common.json: digest with a g" to "entryEndBatch",
        ).map { (case, type) -> "messages/$case: the members of $type are not decoded yet" }

    private val expectedCaseCounts =
        mapOf(
            "records/records.json" to 81,
            "records/frames.json" to 7,
            "records/stream-order.json" to 42,
            "noise/connection-intent.json" to 37,
            "qr/codes.json" to 114,
            "qr/addresses.json" to 46,
            "qr/listener-addresses.json" to 16,
            "messages/json-rules.json" to 51,
            "messages/error.json" to 10,
            "messages/common.json" to 13,
            "messages/control-message.json" to 7,
            "messages/deviceHello.json" to 14,
            "messages/first-record.json" to 25,
            "messages/capabilitiesUpdate.json" to 6,
            "messages/pairingRequest.json" to 19,
            "messages/pairingConfirmation.json" to 4,
            "messages/pairingResult.json" to 9,
            "messages/presenceStatus.json" to 7,
            "messages/callCommand.json" to 7,
            "messages/callCommandResult.json" to 6,
            "messages/callStateChanged.json" to 8,
            "messages/phoneAlertSubscription.json" to 3,
            "messages/phoneAlertState.json" to 5,
            "messages/phoneAlertAcknowledgement.json" to 2,
            "messages/phoneMessage.json" to 8,
            "messages/transferOffer.json" to 41,
            "messages/transferDecision.json" to 12,
            "messages/manifestBatch.json" to 19,
            "messages/resumeState.json" to 41,
            "messages/transferPause.json" to 4,
            "messages/transferContinue.json" to 3,
            "messages/transferResumeRequest.json" to 2,
            "messages/transferCancel.json" to 7,
            "messages/transferCompleted.json" to 4,
            "discovery/payloads.json" to 25,
            "discovery/datagrams.json" to 14,
            "resume/report-checks.json" to 36,
            "paths/rules.json" to 27,
        )
}
