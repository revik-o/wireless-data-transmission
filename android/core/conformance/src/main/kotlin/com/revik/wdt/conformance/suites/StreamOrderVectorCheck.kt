package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonString
import com.revik.wdt.conformance.vectors.RecordVectorCase
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.protocol.record.RecordDisposition
import com.revik.wdt.protocol.record.SessionKind
import com.revik.wdt.protocol.record.StreamOrderChecker

internal object StreamOrderVectorCheck {
    private const val VECTOR_PATH = "records/stream-order.json"
    private const val DEFAULT_STREAM_INDEX = 1

    fun report(): VectorSuiteReport =
        VectorSuiteReport.of(
            VECTOR_PATH,
            RecordVectorCase.load(VECTOR_PATH).cases,
            { case -> CaseExpectation(case.name) { expectedOutcome(case) } },
            { case -> actualOutcome(case) },
        )

    private fun expectedOutcome(case: RecordVectorCase): String {
        val indexName = if (case.expected == "waitsForEntry") "waitsAtRecordIndex" else "violationAtRecordIndex"
        val stoppedAt = if (case.expected == "valid") "" else " at ${case.fields.requireInteger(indexName)}"
        return "${case.expected}$stoppedAt ${textsOf(case, "expectedChunkResults")}"
    }

    private fun actualOutcome(case: RecordVectorCase): String {
        val manifest =
            ListedManifest(case.fields.requireObjects("manifest"), case.fields.requireBoolean("manifestComplete"))
        val hasStreamIndex = "streamIndex" in case.fields.memberNames
        val streamIndex =
            if (hasStreamIndex) case.fields.requireInteger("streamIndex").toInt() else DEFAULT_STREAM_INDEX
        val checker = StreamOrderChecker(SessionKind.TRANSFER_STREAM, streamIndex, manifest)
        val chunkResults = mutableListOf<String>()
        var outcome = "valid"
        var recordIndex = -1
        val records = textsOf(case, "recordsHex")
        while (outcome == "valid" && recordIndex < records.lastIndex) {
            recordIndex++
            outcome = outcomeName { feed(checker, records[recordIndex], chunkResults) }
        }
        val stoppedAt = if (outcome == "valid") "" else " at $recordIndex"
        return "$outcome$stoppedAt $chunkResults"
    }

    private fun feed(
        checker: StreamOrderChecker,
        recordHex: String,
        chunkResults: MutableList<String>,
    ): String {
        when (checker.accept(RecordCodec.decode(hexadecimalBytes(recordHex)))) {
            RecordDisposition.WAITS_FOR_ENTRY -> return "waitsForEntry"
            RecordDisposition.CHUNK_VERIFIED -> chunkResults.add("verified")
            RecordDisposition.CHUNK_DIGEST_MISMATCH -> chunkResults.add("digestMismatch")
            RecordDisposition.ACCEPTED -> Unit
        }
        return "valid"
    }

    private fun textsOf(
        case: RecordVectorCase,
        name: String,
    ): List<String> = case.fields.requireArray(name).map { element -> (element as JsonString).text }
}
