package com.revik.wdt.app

import androidx.test.internal.runner.junit4.AndroidJUnit4ClassRunner
import org.junit.runners.model.FrameworkMethod
import org.junit.runners.model.Statement

class TimeLimitedClassRunner(
    testClass: Class<*>,
) : AndroidJUnit4ClassRunner(testClass) {
    override fun methodBlock(method: FrameworkMethod): Statement {
        val createAndRunTest =
            object : Statement() {
                override fun evaluate() {
                    super@TimeLimitedClassRunner.methodBlock(method).evaluate()
                }
            }
        return TimeLimitedStatement
            .builder()
            .testStatement(createAndRunTest)
            .testName(describeChild(method).displayName)
            .limitMilliseconds(TEST_LIMIT_MILLISECONDS)
            .build()
    }

    private companion object {
        const val TEST_LIMIT_MILLISECONDS = 120_000L
    }
}
