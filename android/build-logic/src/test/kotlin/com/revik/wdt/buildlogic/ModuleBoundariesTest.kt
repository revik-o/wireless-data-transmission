package com.revik.wdt.buildlogic

import org.junit.Rule
import org.junit.rules.TemporaryFolder
import kotlin.test.Test
import kotlin.test.assertTrue

class ModuleBoundariesTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun `a shipped module with an implementation dependency on an unshipped module fails the build`() {
        assertShippedDependencyFails("implementation")
    }

    @Test
    fun `a shipped module with an api dependency on an unshipped module fails the build`() {
        assertShippedDependencyFails("api")
    }

    @Test
    fun `a shipped module with a test dependency on an unshipped module fails the build`() {
        assertShippedDependencyFails("testImplementation")
    }

    @Test
    fun `a shipped module with a runtime only dependency on an unshipped module fails the build`() {
        assertShippedDependencyFails("runtimeOnly")
    }

    @Test
    fun `unshipped modules depending on each other and on a shipped module pass`() {
        val build =
            boundaryBuild(
                shippedDependencies = "",
                toolDependencies = "implementation(project(\":shipped\"))",
            )

        val result = build.run("help")

        assertTrue(result.output.contains("BUILD SUCCESSFUL"), result.output)
    }

    private fun assertShippedDependencyFails(configurationName: String) {
        val build =
            boundaryBuild(
                shippedDependencies = "$configurationName(project(\":tool\"))",
                toolDependencies = "",
            )

        val result = build.runExpectingFailure("help")

        assertTrue(result.output.contains(":shipped depends on :tool"), result.output)
    }

    private fun boundaryBuild(
        shippedDependencies: String,
        toolDependencies: String,
    ): ThrowawayBuild =
        ThrowawayBuild(temporaryFolder.newFolder())
            .rootBuildScript("plugins {\n    id(\"wdt.module-boundaries\")\n}\n")
            .module("tool", unshippedScript(toolDependencies))
            .module("otherTool", unshippedScript("implementation(project(\":tool\"))"))
            .module("shipped", shippedScript(shippedDependencies))

    private fun unshippedScript(dependencies: String): String =
        "plugins {\n    id(\"wdt.kotlin-jvm-unshipped-module\")\n}\n" + dependenciesBlock(dependencies)

    private fun shippedScript(dependencies: String): String =
        "plugins {\n    id(\"wdt.kotlin-jvm-module\")\n}\n" + dependenciesBlock(dependencies)

    private fun dependenciesBlock(dependencies: String): String =
        if (dependencies.isEmpty()) "" else "dependencies {\n    $dependencies\n}\n"
}
