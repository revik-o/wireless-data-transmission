package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.vectors.PathVectorCase
import com.revik.wdt.protocol.transfer.UncheckedRelativePath

internal object PathRulesVectorSuite {
    private const val VECTOR_PATH = "paths/rules.json"

    fun report(): VectorSuiteReport =
        VectorSuiteReport.of(
            VECTOR_PATH,
            PathVectorCase.load(VECTOR_PATH).cases.filterNot { case -> "existingEntries" in case.fields.memberNames },
            { case -> CaseExpectation(case.name) { requireNotNull(case.expected) } },
            { case -> actualOutcome(case.fields.requireString("relativePath")) },
        )

    private fun actualOutcome(text: String): String {
        val components = UncheckedRelativePath(text).pathComponents() ?: return "pathRejected"
        val joined = components.joinToString("/") { component -> component.text }
        return if (joined == text) "accepted" else "accepted with other components"
    }
}
