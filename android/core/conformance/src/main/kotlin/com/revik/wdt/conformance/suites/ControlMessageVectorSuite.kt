package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.vectors.MessageVectorCase
import com.revik.wdt.protocol.message.ControlMessageType

internal object ControlMessageVectorSuite {
    private const val DEVICE_HELLO_FILE = "deviceHello"
    private val filesWithoutType = listOf("json-rules", "common", "control-message")
    private val filesWithReadableIdentifier = setOf("json-rules", "error")

    fun run(): List<VectorSuiteReport> {
        val typeFiles = ControlMessageType.entries.map { type -> type.wireName }
        return (filesWithoutType + typeFiles).map { fileName -> report(fileName) }
    }

    private fun report(fileName: String): VectorSuiteReport {
        val relativePath = "messages/$fileName.json"
        return VectorSuiteReport.of(
            relativePath,
            MessageVectorCase.load(relativePath).cases,
            { case -> CaseExpectation(case.name) { case.expected } },
            { case -> actualOutcome(fileName, case) },
        )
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
