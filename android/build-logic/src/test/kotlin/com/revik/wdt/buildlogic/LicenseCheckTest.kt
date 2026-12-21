package com.revik.wdt.buildlogic

import org.gradle.testkit.runner.TaskOutcome
import org.junit.Rule
import org.junit.rules.TemporaryFolder
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class LicenseCheckTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    private val repository by lazy { LocalMavenRepository(temporaryFolder.newFolder()) }

    @Test
    fun `permissive licenses pass in every configuration`() {
        val permissive = repository.publish("org.example", "permissive", "MIT")
        val build = licenseBuild(shippedDependency = permissive, testDependency = permissive)

        val result = build.run("checkLicenses")

        assertEquals(TaskOutcome.SUCCESS, result.task(":app:checkShippedLicenses")?.outcome)
        assertEquals(TaskOutcome.SUCCESS, result.task(":app:checkBuildAndTestLicenses")?.outcome)
    }

    @Test
    fun `a junit license is accepted outside the release runtime classpaths`() {
        val eclipseLicensed = repository.publish("junit", "junit", "EPL-1.0")
        val build = licenseBuild(shippedDependency = null, testDependency = eclipseLicensed)

        val result = build.run("checkLicenses")

        assertEquals(TaskOutcome.SUCCESS, result.task(":app:checkBuildAndTestLicenses")?.outcome)
    }

    @Test
    fun `a junit license on a release runtime classpath fails the shipped check`() {
        val eclipseLicensed = repository.publish("junit", "junit", "EPL-1.0")
        val build = licenseBuild(shippedDependency = eclipseLicensed, testDependency = null)

        val result = build.runExpectingFailure(":app:checkShippedLicenses")

        assertEquals(TaskOutcome.FAILED, result.task(":app:checkShippedLicenses")?.outcome)
        assertTrue(result.output.contains("junit:junit:1.0"), result.output)
    }

    @Test
    fun `a copyleft license fails the build and test check`() {
        val copyleft = repository.publish("org.example", "copyleft", "GPL-3.0-only")
        val build = licenseBuild(shippedDependency = null, testDependency = copyleft)

        val result = build.runExpectingFailure(":app:checkBuildAndTestLicenses")

        assertEquals(TaskOutcome.FAILED, result.task(":app:checkBuildAndTestLicenses")?.outcome)
        assertTrue(result.output.contains("org.example:copyleft:1.0"), result.output)
    }

    @Test
    fun `the benchmark harness is accepted only outside the release runtime classpaths`() {
        val benchmarkHarness = repository.publish("org.openjdk.jmh", "jmh-core", "GPL-2.0-only")
        val acceptedBuild = licenseBuild(shippedDependency = null, testDependency = benchmarkHarness)
        assertEquals(
            TaskOutcome.SUCCESS,
            acceptedBuild.run(":app:checkBuildAndTestLicenses").task(":app:checkBuildAndTestLicenses")?.outcome,
        )

        val shippedBuild = licenseBuild(shippedDependency = benchmarkHarness, testDependency = null)
        val rejected = shippedBuild.runExpectingFailure(":app:checkShippedLicenses")

        assertTrue(rejected.output.contains("org.openjdk.jmh:jmh-core:1.0"), rejected.output)
    }

    @Test
    fun `the same license under another group is not accepted as the benchmark harness`() {
        val lookalike = repository.publish("org.example", "jmh-core", "GPL-2.0-only")
        val build = licenseBuild(shippedDependency = null, testDependency = lookalike)

        val result = build.runExpectingFailure(":app:checkBuildAndTestLicenses")

        assertTrue(result.output.contains("org.example:jmh-core:1.0"), result.output)
    }

    @Test
    fun `the zero clause BSD license and the LLVM exception are accepted on the shipped classpaths`() {
        val zeroClause = repository.publish("org.example", "zero-clause", "0BSD")
        val llvmException = repository.publish("org.example", "llvm-exception", "Apache-2.0 WITH LLVM-exception")
        val build = licenseBuild(shippedDependency = zeroClause, testDependency = llvmException)

        val result = build.run("checkLicenses")

        assertEquals(TaskOutcome.SUCCESS, result.task(":app:checkShippedLicenses")?.outcome)
        assertEquals(TaskOutcome.SUCCESS, result.task(":app:checkBuildAndTestLicenses")?.outcome)
        val shippedLlvm = licenseBuild(shippedDependency = llvmException, testDependency = null)
        assertEquals(
            TaskOutcome.SUCCESS,
            shippedLlvm.run(":app:checkShippedLicenses").task(":app:checkShippedLicenses")?.outcome,
        )
    }

    @Test
    fun `a named build tool exception is rejected on a shipped classpath`() {
        val namedException = repository.publish("oro", "oro", "Apache-1.1")
        val build = licenseBuild(shippedDependency = namedException, testDependency = namedException)

        val rejected = build.runExpectingFailure(":app:checkShippedLicenses")
        val accepted = build.run(":app:checkBuildAndTestLicenses")

        assertTrue(rejected.output.contains("oro:oro:1.0"), rejected.output)
        assertEquals(TaskOutcome.SUCCESS, accepted.task(":app:checkBuildAndTestLicenses")?.outcome)
    }

    @Test
    fun `a missing shipped classpath fails the shipped check instead of scanning nothing`() {
        val permissive = repository.publish("org.example", "permissive", "MIT")
        val build =
            licenseBuild(
                shippedDependency = permissive,
                testDependency = null,
                shippedConfigurationNames = listOf("legacyReleaseRuntimeClasspath"),
            )

        val result = build.runExpectingFailure(":app:checkShippedLicenses")

        assertTrue(result.output.contains("modernReleaseRuntimeClasspath"), result.output)
    }

    private fun licenseBuild(
        shippedDependency: String?,
        testDependency: String?,
        shippedConfigurationNames: List<String> = BOTH_SHIPPED_CONFIGURATIONS,
    ): ThrowawayBuild =
        ThrowawayBuild(temporaryFolder.newFolder())
            .licensePolicy()
            .rootBuildScript("plugins {\n    id(\"wdt.license-check-aggregation\")\n}\n")
            .module("app", subjectScript(shippedDependency, testDependency, shippedConfigurationNames))

    private fun subjectScript(
        shippedDependency: String?,
        testDependency: String?,
        shippedConfigurationNames: List<String>,
    ): String =
        """
        plugins {
            `java-library`
        }

        repositories {
            maven { url = uri("${repository.uri}") }
        }

        ${shippedConfigurationNames.joinToString("\n") { name -> shippedConfigurationScript(name) }}

        dependencies {
            ${shippedDependency?.let { dependency -> "implementation(\"$dependency\")" }.orEmpty()}
            ${testDependency?.let { dependency -> "testImplementation(\"$dependency\")" }.orEmpty()}
        }
        """.trimIndent()

    private fun shippedConfigurationScript(name: String): String =
        """
        val $name by configurations.creating {
            isCanBeResolved = true
            isCanBeConsumed = false
            extendsFrom(configurations.implementation.get())
        }
        """.trimIndent()

    private companion object {
        val BOTH_SHIPPED_CONFIGURATIONS = listOf("legacyReleaseRuntimeClasspath", "modernReleaseRuntimeClasspath")
    }
}
