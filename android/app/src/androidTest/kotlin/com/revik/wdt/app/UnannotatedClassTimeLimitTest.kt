package com.revik.wdt.app

import org.junit.Rule
import org.junit.Test
import org.junit.rules.TestName
import kotlin.test.assertEquals

class UnannotatedClassTimeLimitTest {
    @get:Rule
    val runningTest = TestName()

    @Test
    fun aTestOfAClassWithoutARequestedRunnerAlsoRunsUnderTheLimit() {
        assertEquals("${runningTest.methodName}(${javaClass.name})", Thread.currentThread().name)
    }
}
