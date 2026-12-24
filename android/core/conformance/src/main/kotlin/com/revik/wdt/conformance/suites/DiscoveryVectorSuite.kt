package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.vectors.DiscoveryVectorCase
import com.revik.wdt.protocol.discovery.DiscoveryDatagramDecoder

internal object DiscoveryVectorSuite {
    private const val KIND_OFFSET = 5
    private const val PAYLOAD_OFFSET = 6

    fun run(): List<VectorSuiteReport> =
        listOf(
            report("discovery/payloads.json") { case -> payloadOutcome(case) },
            report("discovery/datagrams.json") { case -> datagramOutcome(case) },
        )

    private fun report(
        relativePath: String,
        actualOutcomeOf: (DiscoveryVectorCase) -> String,
    ) = VectorSuiteReport.of(
        relativePath,
        DiscoveryVectorCase.load(relativePath).cases,
        { case -> CaseExpectation(case.name) { case.expected } },
        actualOutcomeOf,
    )

    private fun payloadOutcome(case: DiscoveryVectorCase): String {
        val body = case.fields.requireString("json").encodeToByteArray()
        val payload = DiscoveryDatagramDecoder.decodePayload(body) ?: return "dropped"
        val expected =
            case.fields.optionalObject("decoded")?.let { decoded -> plainValue(decoded) } ?: plainValueOf(body)
        return if (discoveryFields(payload) == expected) "valid" else "valid with other fields"
    }

    private fun datagramOutcome(case: DiscoveryVectorCase): String {
        val bytes = hexadecimalBytes(case.fields.requireString("datagramHex"))
        val datagram = DiscoveryDatagramDecoder.decode(bytes) ?: return "dropped"
        val expected = plainValueOf(bytes.copyOfRange(PAYLOAD_OFFSET, bytes.size))
        val isFaithful = datagram.kind.code == bytes[KIND_OFFSET] && discoveryFields(datagram.payload) == expected
        return if (isFaithful) "valid" else "valid with other fields"
    }
}
