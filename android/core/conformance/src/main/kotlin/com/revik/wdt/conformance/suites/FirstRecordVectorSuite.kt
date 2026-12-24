package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.VectorFormatException
import com.revik.wdt.conformance.vectors.MessageVectorCase

internal object FirstRecordVectorSuite {
    private const val VECTOR_PATH = "messages/first-record.json"

    fun report(): VectorSuiteReport =
        VectorSuiteReport.of(
            VECTOR_PATH,
            MessageVectorCase.load(VECTOR_PATH).cases,
            { case -> CaseExpectation(case.name) { case.expected } },
            { case -> actualOutcome(case) },
        )

    private fun actualOutcome(case: MessageVectorCase): String =
        outcomeName {
            val isFromResponder = isSecondChoice(case, "sender", "initiator", "responder")
            if (isSecondChoice(case, "recordPosition", "first", "later")) {
                MessageOutcomes.ofMessage(case, isIdentifierRequired = false)
            } else {
                MessageOutcomes.ofFirstRecord(case, isFromResponder)
            }
        }

    private fun isSecondChoice(
        case: MessageVectorCase,
        memberName: String,
        firstChoice: String,
        secondChoice: String,
    ): Boolean =
        when (val choice = case.fields.requireString(memberName)) {
            firstChoice -> false
            secondChoice -> true
            else -> throw VectorFormatException("$memberName $choice is not known")
        }
}
