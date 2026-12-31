package com.revik.wdt.app

import android.util.Log
import org.junit.runners.model.Statement
import java.util.concurrent.ExecutionException
import java.util.concurrent.FutureTask
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

class TimeLimitedStatement private constructor(
    private val testStatement: Statement,
    private val testName: String,
    private val limitMilliseconds: Long,
) : Statement() {
    override fun evaluate() {
        val testTask = FutureTask { testStatement.evaluate() }
        val testThread = Thread(testTask, testName)
        testThread.isDaemon = true
        testThread.start()
        try {
            testTask.get(limitMilliseconds, TimeUnit.MILLISECONDS)
        } catch (failure: ExecutionException) {
            throw failure.cause ?: failure
        } catch (expiry: TimeoutException) {
            val headline = "$testName did not finish within $limitMilliseconds ms"
            val threadStacks = describeAllThreads(testThread)
            testThread.interrupt()
            Log.e(LOG_TAG, headline)
            threadStacks.forEach { threadStack -> Log.e(LOG_TAG, threadStack) }
            throw AssertionError(threadStacks.joinToString(separator = "\n", prefix = "$headline\n"), expiry)
        }
    }

    private fun describeAllThreads(testThread: Thread): List<String> =
        Thread
            .getAllStackTraces()
            .entries
            .sortedBy { threadEntry -> threadEntry.key != testThread && threadEntry.key.name != "main" }
            .map { threadEntry ->
                val frames = threadEntry.value.joinToString(separator = "") { frame -> "    at $frame\n" }
                "Thread ${threadEntry.key.name}, ${threadEntry.key.state}\n$frames"
            }

    class Builder {
        private var testStatement: Statement? = null
        private var testName: String? = null
        private var limitMilliseconds: Long? = null

        fun testStatement(testStatement: Statement) = apply { this.testStatement = testStatement }

        fun testName(testName: String) = apply { this.testName = testName }

        fun limitMilliseconds(limitMilliseconds: Long) = apply { this.limitMilliseconds = limitMilliseconds }

        fun build() =
            TimeLimitedStatement(
                testStatement = requireNotNull(testStatement) { "testStatement is required" },
                testName = requireNotNull(testName) { "testName is required" },
                limitMilliseconds = requireNotNull(limitMilliseconds) { "limitMilliseconds is required" },
            )
    }

    companion object {
        private const val LOG_TAG = "WdtTestTimeLimit"

        fun builder() = Builder()
    }
}
