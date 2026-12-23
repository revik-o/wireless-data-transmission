package com.revik.wdt.protocol

import com.revik.wdt.conformance.suites.ProtocolVectorSuites
import kotlin.test.Test
import kotlin.test.assertEquals

class ProtocolVectorConformanceTest {
    @Test
    fun `every case of the protocol vector files passes`() {
        val reports = ProtocolVectorSuites.run()

        val counts = reports.associate { report -> report.relativePath to report.passedCount }

        assertEquals(emptyList(), reports.flatMap { report -> report.failures })
        assertEquals(expectedCaseCounts, counts)
    }

    private val expectedCaseCounts =
        mapOf(
            "records/records.json" to 81,
            "records/frames.json" to 7,
            "records/stream-order.json" to 42,
            "noise/connection-intent.json" to 37,
            "qr/codes.json" to 114,
            "qr/addresses.json" to 46,
            "qr/listener-addresses.json" to 16,
        )
}
