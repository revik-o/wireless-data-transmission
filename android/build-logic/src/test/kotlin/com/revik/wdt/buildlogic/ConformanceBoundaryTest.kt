package com.revik.wdt.buildlogic

import org.junit.Rule
import org.junit.rules.TemporaryFolder
import kotlin.test.Test
import kotlin.test.assertTrue

class ConformanceBoundaryTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun `core test implementation and application instrumented test implementation pass`() {
        val build =
            boundaryBuild(
                coreConfigurationName = "testImplementation",
                applicationConfigurationName = "androidTestImplementation",
            )

        val result = build.run("help")

        assertTrue(result.output.contains("BUILD SUCCESSFUL"), result.output)
    }

    @Test
    fun `an implementation dependency of a core module fails the build`() {
        assertViolation(boundaryBuild(coreConfigurationName = "implementation"), ":core:subject implementation")
    }

    @Test
    fun `an api dependency of a core module fails the build`() {
        assertViolation(boundaryBuild(coreConfigurationName = "api"), ":core:subject api")
    }

    @Test
    fun `a test runtime only dependency of a core module fails the build`() {
        assertViolation(boundaryBuild(coreConfigurationName = "testRuntimeOnly"), ":core:subject testRuntimeOnly")
    }

    @Test
    fun `an instrumented test dependency of a core module fails the build`() {
        assertViolation(
            boundaryBuild(coreConfigurationName = "androidTestImplementation"),
            ":core:subject androidTestImplementation",
        )
    }

    @Test
    fun `a test fixtures implementation dependency of a core module fails the build`() {
        assertViolation(
            boundaryBuild(coreConfigurationName = "testFixturesImplementation"),
            ":core:subject testFixturesImplementation",
        )
    }

    @Test
    fun `a test implementation dependency of a module outside core fails the build`() {
        assertViolation(
            boundaryBuild(presentationConfigurationName = "testImplementation"),
            ":presentation testImplementation",
        )
    }

    @Test
    fun `an instrumented test dependency of a module other than the application module fails the build`() {
        assertViolation(
            boundaryBuild(presentationConfigurationName = "androidTestImplementation"),
            ":presentation androidTestImplementation",
        )
    }

    @Test
    fun `an implementation dependency of the application module fails the build`() {
        assertViolation(boundaryBuild(applicationConfigurationName = "implementation"), ":app implementation")
    }

    @Test
    fun `a test implementation dependency of the application module fails the build`() {
        assertViolation(boundaryBuild(applicationConfigurationName = "testImplementation"), ":app testImplementation")
    }

    private fun assertViolation(
        build: ThrowawayBuild,
        consumerDescription: String,
    ) {
        val result = build.runExpectingFailure("help")

        assertTrue(result.output.contains("$consumerDescription depends on :core:conformance"), result.output)
    }

    private fun boundaryBuild(
        coreConfigurationName: String? = null,
        applicationConfigurationName: String? = null,
        presentationConfigurationName: String? = null,
    ): ThrowawayBuild =
        ThrowawayBuild(temporaryFolder.newFolder())
            .rootBuildScript("plugins {\n    id(\"wdt.module-boundaries\")\n}\n")
            .module("core:conformance", "plugins {\n    id(\"wdt.kotlin-jvm-conformance-module\")\n}\n")
            .module("core:subject", moduleScript(coreConfigurationName))
            .module("presentation", moduleScript(presentationConfigurationName))
            .module("app", moduleScript(applicationConfigurationName))

    private fun moduleScript(configurationName: String?): String =
        "plugins {\n    id(\"wdt.kotlin-jvm-module\")\n    `java-test-fixtures`\n}\n" +
            "configurations.create(\"androidTestImplementation\")\n" +
            if (configurationName == null) {
                ""
            } else {
                "dependencies {\n    \"$configurationName\"(project(\":core:conformance\"))\n}\n"
            }
}
