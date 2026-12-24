package com.revik.wdt.conformance.suites

class VectorSuiteReport(
    val relativePath: String,
    private val failureByCase: List<String?>,
) {
    val passedCount: Int get() = failureByCase.count { failure -> failure == null }

    val failures: List<String> get() = failureByCase.filterNotNull()

    internal companion object {
        fun <C> of(
            relativePath: String,
            cases: List<C>,
            expectationOf: (C) -> CaseExpectation,
            actualOutcomeOf: (C) -> String,
        ): VectorSuiteReport =
            VectorSuiteReport(
                relativePath = relativePath,
                failureByCase =
                    cases.map { case ->
                        failureOf(relativePath, expectationOf(case)) { actualOutcomeOf(case) }
                    },
            )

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
