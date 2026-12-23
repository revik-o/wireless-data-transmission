package com.revik.wdt.conformance.suites

internal class CaseExpectation(
    val caseName: String,
    val outcomeOf: () -> String,
)
