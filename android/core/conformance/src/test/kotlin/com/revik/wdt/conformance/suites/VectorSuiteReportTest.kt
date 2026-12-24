package com.revik.wdt.conformance.suites

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class VectorSuiteReportTest {
    @Test
    fun `reports each failing case with its outcomes and carries on after a case that throws`() {
        val report =
            VectorSuiteReport.of(
                "set/file.json",
                listOf("throws", "differs", "passes"),
                { caseName -> CaseExpectation(caseName) { "valid" } },
                { caseName ->
                    check(caseName != "throws") { "boom" }
                    if (caseName == "passes") "valid" else "protocolViolation"
                },
            )

        assertEquals(1, report.passedCount)
        assertEquals(2, report.failures.size)
        assertTrue(report.failures[0].startsWith("set/file.json: throws: expected valid, actual threw "))
        assertTrue("boom" in report.failures[0])
        assertEquals("set/file.json: differs: expected valid, actual protocolViolation", report.failures[1])
    }

    @Test
    fun `names a case whose expected member is missing and carries on`() {
        val report =
            VectorSuiteReport.of(
                "set/file.json",
                listOf("unreadable", "passes"),
                { caseName ->
                    CaseExpectation(caseName) {
                        requireNotNull("valid".takeIf { caseName == "passes" }) { "expected is missing" }
                    }
                },
                { caseName -> if (caseName == "passes") "valid" else "protocolViolation" },
            )

        assertEquals(1, report.passedCount)
        assertTrue(report.failures.single().startsWith("set/file.json: unreadable: expected unreadable, "))
        assertTrue("expected is missing" in report.failures.single())
    }

    @Test
    fun `names an unjudged case with its reason and never counts that case as passed`() {
        val report =
            VectorSuiteReport.of(
                "set/file.json",
                listOf("unjudged", "passes"),
                { caseName -> CaseExpectation(caseName) { "valid" } },
                { "valid" },
                { caseName -> "not decoded yet".takeIf { caseName == "unjudged" } },
            )

        assertEquals(1, report.passedCount)
        assertEquals(emptyList(), report.failures)
        assertEquals(listOf("set/file.json: unjudged: not decoded yet"), report.unjudged)
    }
}
