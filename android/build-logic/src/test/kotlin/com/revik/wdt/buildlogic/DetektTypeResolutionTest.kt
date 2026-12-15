package com.revik.wdt.buildlogic

import org.gradle.testkit.runner.TaskOutcome
import org.junit.Rule
import org.junit.rules.TemporaryFolder
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class DetektTypeResolutionTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun `a type resolution violation in main sources fails check`() {
        val build = fixture(mainSource = VIOLATING_SOURCE, testSource = CLEAN_TEST_SOURCE)

        val result = build.runExpectingFailure(":subject:check", "--continue")

        assertEquals(TaskOutcome.FAILED, result.task(":subject:detektMain")?.outcome)
        assertTrue(result.output.contains("ForbiddenMethodCall"), result.output)
    }

    @Test
    fun `a type resolution violation in test sources fails check`() {
        val build = fixture(mainSource = CLEAN_MAIN_SOURCE, testSource = VIOLATING_TEST_SOURCE)

        val result = build.runExpectingFailure(":subject:check", "--continue")

        assertEquals(TaskOutcome.FAILED, result.task(":subject:detektTest")?.outcome)
        assertTrue(result.output.contains("ForbiddenMethodCall"), result.output)
    }

    @Test
    fun `the static check command from the project guide fails on a type resolution violation`() {
        val build = fixture(mainSource = VIOLATING_SOURCE, testSource = CLEAN_TEST_SOURCE)

        val result = build.runExpectingFailure(*STATIC_CHECK_COMMAND, "--continue")

        assertEquals(TaskOutcome.FAILED, result.task(":subject:detektMain")?.outcome)
        assertTrue(result.output.contains("ForbiddenMethodCall"), result.output)
    }

    @Test
    fun `the plain detekt task does not see the violation`() {
        val build = fixture(mainSource = VIOLATING_SOURCE, testSource = CLEAN_TEST_SOURCE)

        val result = build.run(":subject:detekt")

        assertEquals(TaskOutcome.SUCCESS, result.task(":subject:detekt")?.outcome)
        assertFalse(result.output.contains("ForbiddenMethodCall"), result.output)
    }

    @Test
    fun `clean sources pass check and the static check command`() {
        val build = fixture(mainSource = CLEAN_MAIN_SOURCE, testSource = CLEAN_TEST_SOURCE)

        val checkResult = build.run(":subject:check")
        val commandResult = build.run(*STATIC_CHECK_COMMAND)

        assertEquals(TaskOutcome.SUCCESS, checkResult.task(":subject:detektMain")?.outcome)
        assertEquals(TaskOutcome.SUCCESS, checkResult.task(":subject:detektTest")?.outcome)
        assertTrue(commandResult.output.contains("BUILD SUCCESSFUL"), commandResult.output)
    }

    @Test
    fun `check runs the type resolution tasks and not the plain detekt task`() {
        val build = fixture(mainSource = CLEAN_MAIN_SOURCE, testSource = CLEAN_TEST_SOURCE)

        val scheduledTasks =
            build
                .run(":subject:check", "--dry-run")
                .output
                .lines()
                .filter { line -> line.startsWith(":subject:detekt") }
                .map { line -> line.substringBefore(" ") }

        assertTrue(scheduledTasks.contains(":subject:detektMain"), scheduledTasks.toString())
        assertTrue(scheduledTasks.contains(":subject:detektTest"), scheduledTasks.toString())
        assertFalse(scheduledTasks.contains(":subject:detekt"), scheduledTasks.toString())
    }

    private fun fixture(
        mainSource: String,
        testSource: String,
    ): ThrowawayBuild =
        ThrowawayBuild(temporaryFolder.newFolder())
            .module(moduleIdentifier = "subject", buildScript = "plugins {\n    id(\"wdt.kotlin-jvm-module\")\n}\n")
            .source(
                moduleIdentifier = "subject",
                sourceFileName = "probe/Greeter.kt",
                sourceText = mainSource.trimStart(),
            ).testSource(
                moduleIdentifier = "subject",
                sourceFileName = "probe/GreeterTest.kt",
                sourceText = testSource.trimStart(),
            ).file(relativePath = "config/detekt/detekt.yml", text = FORBIDDEN_METHOD_CALL_CONFIGURATION.trimStart())

    private companion object {
        val STATIC_CHECK_COMMAND = arrayOf("detektMain", "detektTest", "ktlintCheck", "animalsnifferMain")
        const val FORBIDDEN_METHOD_CALL_CONFIGURATION =
            """
style:
  ForbiddenMethodCall:
    active: true
"""
        const val CLEAN_MAIN_SOURCE =
            """
package probe

class Greeter {
    fun greet(name: String): String = "hello ${'$'}name"
}
"""
        const val VIOLATING_SOURCE =
            """
package probe

class Greeter {
    fun greet(name: String): String {
        println(name)
        return "hello ${'$'}name"
    }
}
"""
        const val CLEAN_TEST_SOURCE =
            """
package probe

import kotlin.test.Test
import kotlin.test.assertEquals

class GreeterTest {
    @Test
    fun greeting() {
        assertEquals("hello world", Greeter().greet("world"))
    }
}
"""
        const val VIOLATING_TEST_SOURCE =
            """
package probe

import kotlin.test.Test

class GreeterTest {
    @Test
    fun greeting() {
        println(Greeter().greet("world"))
    }
}
"""
    }
}
