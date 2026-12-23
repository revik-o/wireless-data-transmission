package com.revik.wdt.conformance.vectors

import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class VectorCopySelfCheckTest {
    @Test
    fun `every copied vector file loads with the newest protocol revision and its case count`() {
        val problems = VectorCopySelfCheck().problems()

        assertTrue(problems.isEmpty(), problems.joinToString("\n"))
    }

    @Test
    fun `the copy indexes every vector file of the repository`() {
        val sourceDirectory = File(REPOSITORY_VECTOR_DIRECTORY)
        val sourcePaths =
            sourceDirectory
                .walkTopDown()
                .filter { candidate -> candidate.isFile && candidate.extension == "json" }
                .map { vectorFile -> vectorFile.relativeTo(sourceDirectory).invariantSeparatorsPath }
                .sorted()
                .toList()

        val indexedPaths =
            VectorIndexEntry
                .parseIndex(VectorResources.readIndexText())
                .map { entry -> entry.relativePath }

        assertTrue(sourcePaths.isNotEmpty())
        assertEquals(sourcePaths, indexedPaths)
    }

    @Test
    fun `typed loaders expose the fields of their set`() {
        val sasCodes = SasVectorCase.load("sas/codes.json")
        val happyPath = ReliabilityVector.load("reliability/sender-happy-path.json")

        assertEquals("sasCodes", sasCodes.header.vectorSet)
        assertEquals("all zero bytes", sasCodes.cases.first().name)
        assertEquals("sender", happyPath.role)
        assertEquals(happyPath.steps.size, happyPath.caseCount)
    }

    private companion object {
        const val REPOSITORY_VECTOR_DIRECTORY = "../../../docs/protocol/vectors"
    }
}
