package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonArray
import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.ResumeReportVectorCase
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ReceivedControlMessage
import com.revik.wdt.protocol.message.ResumeState
import com.revik.wdt.protocol.resume.AcceptedResumePage
import com.revik.wdt.protocol.resume.ResumePageVerdict
import com.revik.wdt.protocol.resume.ResumeReportCheck

internal object ResumeReportVectorSuite {
    private const val VECTOR_PATH = "resume/report-checks.json"

    fun report(): VectorSuiteReport =
        VectorSuiteReport.of(
            VECTOR_PATH,
            ResumeReportVectorCase.load(VECTOR_PATH).cases,
            { case -> CaseExpectation(case.name) { expectedOutcome(case) } },
            { case -> outcomeName { ReportRun(case).outcome() } },
        )

    private fun expectedOutcome(case: ResumeReportVectorCase): String =
        case.malformedPageIndex?.let { pageIndex -> "${case.expected} at page $pageIndex" } ?: case.expected

    private class ReportRun(
        private val case: ResumeReportVectorCase,
    ) {
        private val journal = VectorSenderJournal(case.journalEntries)
        private var nextCheck: ResumeReportCheck? = ResumeReportCheck()

        fun outcome(): String =
            case.pages.indices.firstNotNullOfOrNull { pageIndex -> failureAt(pageIndex) } ?: "accepted"

        private fun failureAt(pageIndex: Int): String? {
            val check = nextCheck ?: return "no check is left for page $pageIndex"
            val verdict = check.checkPage(decoded(case.pages[pageIndex]), journal)
            nextCheck = (verdict as? ResumePageVerdict.Continues)?.nextPageCheck
            return when (verdict) {
                ResumePageVerdict.Malformed -> "malformedMessage at page $pageIndex"
                is ResumePageVerdict.Continues -> handOnFailure(pageIndex, verdict.acceptedPage)
                is ResumePageVerdict.Completes -> handOnFailure(pageIndex, verdict.acceptedPage)
            }
        }

        private fun handOnFailure(
            pageIndex: Int,
            acceptedPage: AcceptedResumePage,
        ): String? =
            when {
                messageFields(acceptedPage.resumeState) != handedOn(case.pages[pageIndex]) -> {
                    "other members at page $pageIndex"
                }

                (nextCheck == null) != (pageIndex == case.pages.lastIndex) -> {
                    "wrong end at page $pageIndex"
                }

                else -> {
                    null
                }
            }

        private fun decoded(page: JsonObject): ResumeState {
            val received = ControlMessageDecoder.decode(compactJson(page).encodeToByteArray())
            return (received as ReceivedControlMessage.Valid).message as ResumeState
        }

        private fun handedOn(page: JsonObject): Any? {
            val currentEntries =
                page.requireObjects("partialEntries").filter { entry ->
                    entry.requireInteger("restartCount") == journal.restartCount(entry.requireInteger("entryIndex"))
                }
            return plainValue(JsonObject(page.members + ("partialEntries" to JsonArray(currentEntries))))
        }
    }
}
