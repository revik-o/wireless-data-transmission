package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.vectors.MessageVectorCase
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ControlMessageType
import com.revik.wdt.protocol.message.ReceivedControlMessage

internal object ControlMessageVectorSuite {
    private const val DEVICE_HELLO_FILE = "deviceHello"
    private val filesWithoutType = listOf("json-rules", "common", "control-message")
    private val filesWithReadableIdentifier = setOf("json-rules", "error")
    private val expectationsThatNeedMembers = setOf("valid", "malformedMessage", "declined")

    val typesNotYetDecoded =
        listOf(
            "transferOffer",
            "transferDecision",
            "manifestBatch",
            "chunkAcknowledgementBatch",
            "chunkRejection",
            "entryEndBatch",
            "entryCompletionBatch",
            "entryRestart",
            "entryRestartRequest",
            "entryUnavailable",
            "transferPause",
            "transferContinue",
            "transferResumeRequest",
            "resumeState",
            "transferCancel",
            "transferCompleted",
            "clipboardItem",
            "clipboardFilesRequest",
        )

    fun run(): List<VectorSuiteReport> {
        val typeFiles =
            ControlMessageType.entries
                .map { type -> type.wireName }
                .filterNot { wireName -> wireName in typesNotYetDecoded }
        return (filesWithoutType + typeFiles).map { fileName -> report(fileName) }
    }

    private fun report(fileName: String): VectorSuiteReport {
        val relativePath = "messages/$fileName.json"
        return VectorSuiteReport.of(
            relativePath,
            MessageVectorCase.load(relativePath).cases,
            { case -> CaseExpectation(case.name) { case.expected } },
            { case -> actualOutcome(fileName, case) },
            { case -> unjudgedReason(case) },
        )
    }

    private fun unjudgedReason(case: MessageVectorCase): String? {
        val received = runCatching { ControlMessageDecoder.decode(MessageOutcomes.bodyOf(case)) }.getOrNull()
        val wireName = (received as? ReceivedControlMessage.NotImplemented)?.type?.wireName
        val isUnjudged = wireName in typesNotYetDecoded && case.expected in expectationsThatNeedMembers
        return "the members of $wireName are not decoded yet".takeIf { isUnjudged }
    }

    private fun actualOutcome(
        fileName: String,
        case: MessageVectorCase,
    ): String =
        outcomeName {
            if (fileName == DEVICE_HELLO_FILE) {
                MessageOutcomes.ofFirstRecord(case, isFromResponder = false)
            } else {
                MessageOutcomes.ofMessage(case, fileName in filesWithReadableIdentifier)
            }
        }
}
