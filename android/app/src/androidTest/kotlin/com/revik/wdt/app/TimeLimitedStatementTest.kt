package com.revik.wdt.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.AssumptionViolatedException
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TestName
import org.junit.runner.RunWith
import org.junit.runners.model.Statement
import java.util.concurrent.CountDownLatch
import kotlin.test.assertContains
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertSame

@RunWith(AndroidJUnit4::class)
class TimeLimitedStatementTest {
    @get:Rule
    val runningTest = TestName()

    @Test
    fun aTestRunsOnTheTimeLimitedThreadNamedAfterTheTest() {
        assertEquals("${runningTest.methodName}(${javaClass.name})", Thread.currentThread().name)
    }

    @Test
    fun aStatementThatNeverFinishesFailsWithItsNameAndTheMainThreadStack() {
        val release = CountDownLatch(1)
        val statement =
            timeLimitedStatement("planted statement that never finishes", SHORT_LIMIT_MILLISECONDS) { release.await() }
        try {
            val failure = assertFailsWith<AssertionError> { statement.evaluate() }

            val report = failure.message.orEmpty()
            assertContains(report, "planted statement that never finishes did not finish within 200 ms")
            assertContains(report, "Thread main")
        } finally {
            release.countDown()
        }
    }

    @Test
    fun anAssertionErrorArrivesUnchanged() {
        val plantedFailure = AssertionError("planted assertion failure")
        val statement =
            timeLimitedStatement("planted failing statement", GENEROUS_LIMIT_MILLISECONDS) { throw plantedFailure }

        val failure = assertFailsWith<AssertionError> { statement.evaluate() }

        assertSame(plantedFailure, failure)
    }

    @Test
    fun aViolatedAssumptionArrivesUnchanged() {
        val plantedViolation = AssumptionViolatedException("planted violated assumption")
        val statement =
            timeLimitedStatement("planted skipped statement", GENEROUS_LIMIT_MILLISECONDS) { throw plantedViolation }

        val violation = assertFailsWith<AssumptionViolatedException> { statement.evaluate() }

        assertSame(plantedViolation, violation)
    }

    private fun timeLimitedStatement(
        testName: String,
        limitMilliseconds: Long,
        testBody: () -> Unit,
    ): TimeLimitedStatement {
        val testStatement =
            object : Statement() {
                override fun evaluate() = testBody()
            }
        return TimeLimitedStatement
            .builder()
            .testStatement(testStatement)
            .testName(testName)
            .limitMilliseconds(limitMilliseconds)
            .build()
    }

    private companion object {
        const val SHORT_LIMIT_MILLISECONDS = 200L
        const val GENEROUS_LIMIT_MILLISECONDS = 60_000L
    }
}
