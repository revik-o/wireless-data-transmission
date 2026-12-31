package com.revik.wdt.app

import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Ignore
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runner.Runner
import org.junit.runners.model.RunnerBuilder

class TimeLimitedRunnerBuilder : RunnerBuilder() {
    override fun runnerForClass(testClass: Class<*>): Runner? =
        if (isJUnit4TestClass(testClass)) TimeLimitedClassRunner(testClass) else null

    private fun isJUnit4TestClass(testClass: Class<*>): Boolean {
        val requestedRunner = testClass.getAnnotation(RunWith::class.java)?.value
        return (requestedRunner == null || requestedRunner == AndroidJUnit4::class) &&
            !testClass.isAnnotationPresent(Ignore::class.java) &&
            declaresTests(testClass)
    }

    private fun declaresTests(testClass: Class<*>): Boolean =
        runCatching { testClass.methods.any { method -> method.isAnnotationPresent(Test::class.java) } }
            .onFailure { failure -> Log.w(LOG_TAG, "No time limit for ${testClass.name}: $failure") }
            .getOrDefault(false)

    private companion object {
        const val LOG_TAG = "WdtTestTimeLimit"
    }
}
