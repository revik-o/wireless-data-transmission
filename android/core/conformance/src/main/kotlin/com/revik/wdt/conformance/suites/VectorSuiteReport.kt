package com.revik.wdt.conformance.suites

class VectorSuiteReport(
    val relativePath: String,
    private val failureByCase: List<String?>,
    val unjudged: List<String> = emptyList(),
) {
    val passedCount: Int get() = failureByCase.count { failure -> failure == null }

    val failures: List<String> get() = failureByCase.filterNotNull()

    internal companion object {
        fun <C> of(
            relativePath: String,
            cases: List<C>,
            expectationOf: (C) -> CaseExpectation,
            actualOutcomeOf: (C) -> String,
            unjudgedReasonOf: (C) -> String? = { null },
        ): VectorSuiteReport {
            val reasonByCase = cases.map { case -> case to unjudgedReasonOf(case) }
            return VectorSuiteReport(
                relativePath = relativePath,
                failureByCase =
                    reasonByCase
                        .filter { judged -> judged.second == null }
                        .map { judged ->
                            failureOf(relativePath, expectationOf(judged.first)) { actualOutcomeOf(judged.first) }
                        },
                unjudged =
                    reasonByCase.mapNotNull { (case, reason) ->
                        reason?.let { present -> "$relativePath: ${expectationOf(case).caseName}: $present" }
                    },
            )
        }

        private fun failureOf(
            relativePath: String,
            expectation: CaseExpectation,
            actualOutcomeOf: () -> String,
        ): String? {
            val expected = runCatching { expectation.outcomeOf() }
            val expectedOutcome = expected.getOrElse { thrown -> "unreadable, $thrown" }
            val actualOutcome = runCatching { actualOutcomeOf() }.getOrElse { thrown -> "threw $thrown" }
            return "$relativePath: ${expectation.caseName}: expected $expectedOutcome, actual $actualOutcome"
                .takeIf { expected.isFailure || actualOutcome != expectedOutcome }
        }
    }
}
