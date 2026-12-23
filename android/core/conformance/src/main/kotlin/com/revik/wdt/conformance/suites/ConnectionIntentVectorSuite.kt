package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.JsonReader
import com.revik.wdt.conformance.vectors.MessageVectorCase
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentDecoder
import java.io.StringReader

internal object ConnectionIntentVectorSuite {
    private const val VECTOR_PATH = "noise/connection-intent.json"

    fun run(): List<VectorSuiteReport> =
        listOf(
            VectorSuiteReport.of(
                VECTOR_PATH,
                MessageVectorCase.load(VECTOR_PATH).cases,
                { case -> CaseExpectation(case.name) { case.expected } },
                { case -> actualOutcome(case) },
            ),
        )

    private fun actualOutcome(case: MessageVectorCase): String =
        outcomeName {
            val json = case.fields.requireString("json")
            val intent = ConnectionIntentDecoder.decode(json.encodeToByteArray())
            val sources =
                listOfNotNull(
                    JsonReader.read(StringReader(json)) as JsonObject,
                    case.fields.optionalObject("decoded"),
                )
            if (sources.all { source -> matches(intent, source) }) "valid" else "valid as $intent"
        }

    private fun matches(
        intent: ConnectionIntent,
        members: JsonObject,
    ): Boolean {
        val purpose = members.requireString("connectionPurpose")
        return when (intent) {
            is ConnectionIntent.Control -> {
                purpose == "control" && intent.pairingToken?.text == members.optionalString("pairingToken")
            }

            is ConnectionIntent.TransferData -> {
                purpose == "transferData" &&
                    intent.transferIdentifier.text == members.requireString("transferIdentifier") &&
                    intent.streamIndex.toLong() == members.requireInteger("streamIndex")
            }

            ConnectionIntent.Presence -> {
                purpose == "presence"
            }
        }
    }
}
