package com.revik.wdt.buildlogic

import org.junit.Rule
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class CoreSuppressionTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun `no main source of a core module holds a suppression`() {
        val coreDirectory = File(checkNotNull(System.getProperty("wdt.coreDirectory")))

        assertTrue(mainSources(coreDirectory).any { source -> source.name == "NoiseXxHandshake.kt" })
        assertEquals(emptyList(), sourcesWithSuppression(coreDirectory))
    }

    @Test
    fun `a planted suppression in a main source is found`() {
        val coreDirectory = temporaryFolder.newFolder()
        plant(coreDirectory, "crypto/src/main/kotlin/Lowercase.kt", "@file:Suppress(\"invisible_Reference\")\n")
        plant(coreDirectory, "protocol/src/main/kotlin/deep/Alias.kt", "import kotlin.Suppress as Quiet\n")
        plant(coreDirectory, "crypto/src/test/kotlin/Allowed.kt", "@file:Suppress(\"UnusedParameter\")\n")

        assertEquals(
            listOf("crypto/src/main/kotlin/Lowercase.kt", "protocol/src/main/kotlin/deep/Alias.kt"),
            sourcesWithSuppression(coreDirectory),
        )
    }

    private fun plant(
        coreDirectory: File,
        relativePath: String,
        text: String,
    ) {
        val source = File(coreDirectory, relativePath)
        source.parentFile.mkdirs()
        source.writeText(text)
    }

    private fun sourcesWithSuppression(coreDirectory: File): List<String> =
        mainSources(coreDirectory)
            .filter { source -> source.readText().contains("Suppress") }
            .map { source -> source.relativeTo(coreDirectory).invariantSeparatorsPath }
            .sorted()

    private fun mainSources(coreDirectory: File): List<File> =
        coreDirectory.listFiles().orEmpty().flatMap { moduleDirectory ->
            File(moduleDirectory, "src/main").walkTopDown().filter { candidate -> candidate.isFile }.toList()
        }
}
