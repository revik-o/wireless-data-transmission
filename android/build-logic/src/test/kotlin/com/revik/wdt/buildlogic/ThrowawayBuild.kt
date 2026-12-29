package com.revik.wdt.buildlogic

import org.gradle.testkit.runner.BuildResult
import org.gradle.testkit.runner.GradleRunner
import java.io.File

class ThrowawayBuild(
    private val rootDirectory: File,
) {
    private val moduleIdentifiers = mutableListOf<String>()

    fun module(
        moduleIdentifier: String,
        buildScript: String,
    ): ThrowawayBuild {
        val moduleDirectory = File(rootDirectory, moduleDirectoryPath(moduleIdentifier))
        moduleDirectory.mkdirs()
        File(moduleDirectory, "build.gradle.kts").writeText(buildScript)
        moduleIdentifiers.add(moduleIdentifier)
        return this
    }

    fun source(
        moduleIdentifier: String,
        sourceFileName: String,
        sourceText: String,
    ): ThrowawayBuild = writeSource(moduleIdentifier, "main", sourceFileName, sourceText)

    fun testSource(
        moduleIdentifier: String,
        sourceFileName: String,
        sourceText: String,
    ): ThrowawayBuild = writeSource(moduleIdentifier, "test", sourceFileName, sourceText)

    fun file(
        relativePath: String,
        text: String,
    ): ThrowawayBuild {
        val target = File(rootDirectory, relativePath)
        target.parentFile.mkdirs()
        target.writeText(text)
        return this
    }

    fun repositorySources(moduleIdentifier: String): ThrowawayBuild {
        val moduleDirectory = File(rootDirectory, moduleDirectoryPath(moduleIdentifier))
        File(requiredProperty("wdt.${moduleIdentifier.substringAfterLast(':')}SourceDirectory"))
            .copyRecursively(File(moduleDirectory, "src/main"))
        return this
    }

    fun repositoryDetektConfiguration(): ThrowawayBuild =
        file("config/detekt/detekt.yml", File(requiredProperty(DETEKT_CONFIGURATION_PROPERTY)).readText())

    fun licensePolicy(): ThrowawayBuild {
        val policyDirectory = File(requiredProperty(LICENSE_POLICY_PROPERTY))
        policyDirectory.listFiles().orEmpty().forEach { policyFile ->
            file("config/licenses/${policyFile.name}", policyFile.readText())
        }
        return this
    }

    fun rootBuildScript(buildScript: String): ThrowawayBuild {
        File(rootDirectory, "build.gradle.kts").writeText(buildScript)
        return this
    }

    fun report(moduleIdentifier: String): File =
        File(rootDirectory, "${moduleDirectoryPath(moduleIdentifier)}/build/reports/animalsniffer/main.text")

    fun run(vararg arguments: String): BuildResult = runner(arguments).build()

    fun runExpectingFailure(vararg arguments: String): BuildResult = runner(arguments).buildAndFail()

    private fun runner(arguments: Array<out String>): GradleRunner {
        writeSettings()
        return GradleRunner
            .create()
            .withProjectDir(rootDirectory)
            .withPluginClasspath()
            .withTestKitDir(File(requiredProperty(GRADLE_USER_HOME_PROPERTY)))
            .withArguments(*arguments, "--stacktrace")
    }

    private fun writeSource(
        moduleIdentifier: String,
        sourceSetName: String,
        sourceFileName: String,
        sourceText: String,
    ): ThrowawayBuild {
        val sourceFile =
            File(rootDirectory, "${moduleDirectoryPath(moduleIdentifier)}/src/$sourceSetName/kotlin/$sourceFileName")
        sourceFile.parentFile.mkdirs()
        sourceFile.writeText(sourceText)
        return this
    }

    private fun writeSettings() {
        val includes = moduleIdentifiers.joinToString("\n") { moduleIdentifier -> "include(\":$moduleIdentifier\")" }
        File(rootDirectory, "settings.gradle.kts").writeText(
            """
            dependencyResolutionManagement {
                repositories {
                    mavenCentral()
                    google()
                }
                versionCatalogs {
                    create("libs") {
                        from(files("${File(requiredProperty(VERSION_CATALOG_PROPERTY)).invariantSeparatorsPath}"))
                    }
                }
            }

            rootProject.name = "throwaway"

            $includes
            """.trimIndent(),
        )
    }

    private fun moduleDirectoryPath(moduleIdentifier: String): String = moduleIdentifier.replace(':', '/')

    private fun requiredProperty(propertyName: String): String =
        checkNotNull(System.getProperty(propertyName)) { "Missing system property $propertyName" }

    private companion object {
        const val GRADLE_USER_HOME_PROPERTY = "wdt.gradleUserHomeDirectory"
        const val VERSION_CATALOG_PROPERTY = "wdt.versionCatalogFile"
        const val LICENSE_POLICY_PROPERTY = "wdt.licensePolicyDirectory"
        const val DETEKT_CONFIGURATION_PROPERTY = "wdt.detektConfigurationFile"
    }
}
