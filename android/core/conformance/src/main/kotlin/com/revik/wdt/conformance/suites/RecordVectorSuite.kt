package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.RecordVectorCase
import com.revik.wdt.protocol.record.ManifestBoundsCheck
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.protocol.record.RecordDisposition
import com.revik.wdt.protocol.record.SessionKind

internal object RecordVectorSuite {
    private const val DATA_STREAM_INDEX = 1

    private val sessionKinds =
        mapOf(
            "transferStream" to SessionKind.TRANSFER_STREAM,
            "presence" to SessionKind.PRESENCE,
            "withoutTransfer" to SessionKind.WITHOUT_TRANSFER,
        )

    fun run(): List<VectorSuiteReport> =
        listOf(
            report("records/records.json", ::recordOutcome),
            report("records/frames.json", ::frameOutcome),
            StreamOrderVectorCheck.report(),
        )

    private fun report(
        relativePath: String,
        actualOutcomeOf: (RecordVectorCase) -> String,
    ) = VectorSuiteReport.of(
        relativePath,
        RecordVectorCase.load(relativePath).cases,
        { case -> CaseExpectation(case.name) { case.expected } },
        actualOutcomeOf,
    )

    private fun frameOutcome(case: RecordVectorCase): String =
        outcomeName {
            RecordCodec.checkTransportFrameLength(case.fields.requireInteger("frameLength").toInt())
            "valid"
        }

    private fun recordOutcome(case: RecordVectorCase): String =
        outcomeName {
            val plaintext = plaintextOf(case)
            val record = RecordCodec.decode(plaintext)
            val disposition = dispositionName(record, case.fields.optionalObject("context"))
            val isDecodedAsExpected =
                RecordVectorFields.matches(record, case.fields.optionalObject("decoded")) &&
                    RecordCodec.encode(record).contentEquals(plaintext)
            if (disposition != "valid" || isDecodedAsExpected) disposition else "valid with other decoded values"
        }

    private fun dispositionName(
        record: Record,
        context: JsonObject?,
    ): String {
        val sessionKind = sessionKinds.getValue(context?.optionalString("sessionKind") ?: "transferStream")
        sessionKind.requireAllows(record)
        val manifest =
            context?.takeIf { present -> "manifest" in present.memberNames }?.let { present ->
                ListedManifest(
                    present.requireObjects("manifest"),
                    "manifestComplete" in present.memberNames && present.requireBoolean("manifestComplete"),
                )
            }
        val isWaiting =
            manifest != null && record is Record.ChunkRecord &&
                ManifestBoundsCheck(manifest, DATA_STREAM_INDEX).check(record) == RecordDisposition.WAITS_FOR_ENTRY
        return if (isWaiting) "waitsForEntry" else "valid"
    }

    private fun plaintextOf(case: RecordVectorCase): ByteArray {
        val generator =
            case.fields.optionalObject("payloadGenerator")
                ?: return hexadecimalBytes(case.fields.requireString("recordHex"))
        val startOffset = generator.requireInteger("startOffset")
        val payload =
            ByteArray(generator.requireInteger("length").toInt()) { index ->
                (0 until Long.SIZE_BYTES)
                    .fold(0L) { folded, byteIndex ->
                        folded xor ((startOffset + index) ushr (byteIndex * Byte.SIZE_BITS))
                    }.toByte()
            }
        return hexadecimalBytes(case.fields.requireString("recordHeaderHex")) + payload
    }
}
