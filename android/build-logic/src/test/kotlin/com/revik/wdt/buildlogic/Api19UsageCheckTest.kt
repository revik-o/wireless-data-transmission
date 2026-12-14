package com.revik.wdt.buildlogic

import org.gradle.testkit.runner.TaskOutcome
import org.junit.Rule
import org.junit.rules.TemporaryFolder
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class Api19UsageCheckTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun `a call to java time Instant fails the check and names the class`() {
        val build =
            singleModuleBuild(
                convention = CHECKED_CONVENTION,
                sourceText =
                    """
                    package probe

                    class Clock {
                        fun now(): Any = java.time.Instant.now()
                    }
                    """.trimIndent(),
            )

        val result = build.runExpectingFailure(":subject:animalsnifferMain")

        assertEquals(TaskOutcome.FAILED, result.task(":subject:animalsnifferMain")?.outcome)
        assertTrue(result.output.contains("java.time.Instant"), result.output)
        assertTrue(build.report("subject").readText().contains("java.time.Instant"))
    }

    @Test
    fun `check depends on the animalsniffer task of the main source set only`() {
        val build =
            singleModuleBuild(
                convention = CHECKED_CONVENTION,
                sourceText = CLEAN_SOURCE,
            )

        val result = build.run(":subject:check", "--dry-run")

        assertTrue(result.output.contains(":subject:animalsnifferMain"), result.output)
        assertFalse(result.output.contains(":subject:animalsnifferTest"), result.output)
    }

    @Test
    fun `a lambda and a string template pass the check`() {
        val build =
            singleModuleBuild(
                convention = CHECKED_CONVENTION,
                sourceText = CLEAN_SOURCE,
            )

        val result = build.run(":subject:animalsnifferMain")

        assertEquals(TaskOutcome.SUCCESS, result.task(":subject:animalsnifferMain")?.outcome)
        assertTrue(result.output.contains("BUILD SUCCESSFUL"), result.output)
    }

    @Test
    fun `the unshipped convention has no animalsniffer task and accepts java time`() {
        val build =
            singleModuleBuild(
                convention = UNSHIPPED_CONVENTION,
                sourceText =
                    """
                    package probe

                    class Clock {
                        fun now(): Any = java.time.Instant.now()
                    }
                    """.trimIndent(),
            )

        val compileResult = build.run(":subject:compileKotlin")
        val taskListing = build.run(":subject:tasks", "--all").output

        assertEquals(TaskOutcome.SUCCESS, compileResult.task(":subject:compileKotlin")?.outcome)
        assertFalse(taskListing.contains("animalsnifferMain"), taskListing)
    }

    private fun singleModuleBuild(
        convention: String,
        sourceText: String,
    ): ThrowawayBuild =
        ThrowawayBuild(temporaryFolder.newFolder())
            .module(moduleIdentifier = "subject", buildScript = "plugins {\n    id(\"$convention\")\n}\n")
            .source(moduleIdentifier = "subject", sourceFileName = "Probe.kt", sourceText = sourceText)

    private companion object {
        const val CHECKED_CONVENTION = "wdt.kotlin-jvm-module"
        const val UNSHIPPED_CONVENTION = "wdt.kotlin-jvm-unshipped-module"
        const val CLEAN_SOURCE =
            """
            package probe

            class Greeter {
                private val describe: (Int) -> String = { count -> "count=${'$'}count" }

                fun greet(count: Int): String = describe(count)
            }
            """
    }
}
