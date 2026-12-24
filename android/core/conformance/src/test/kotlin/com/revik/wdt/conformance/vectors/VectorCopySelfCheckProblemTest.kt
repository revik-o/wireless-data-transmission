package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.JsonReader
import com.revik.wdt.conformance.json.VectorFormatException
import java.io.StringReader
import kotlin.test.Test
import kotlin.test.assertEquals

class VectorCopySelfCheckProblemTest {
    @Test
    fun `a complete copy with matching revisions and counts has no problems`() {
        val problems = VectorCopySelfCheck(vectorSource(everySetIndexLines())).problems()

        assertEquals(emptyList(), problems)
    }

    @Test
    fun `reports a file whose protocol revision is not the newest`() {
        val documents = mapOf(SAS_PATH to sasDocument(protocolRevision = "2026-12-23, WP-1.3c", caseCount = 1))

        val problems = VectorCopySelfCheck(vectorSource(everySetIndexLines(), documents)).problems()

        assertEquals(listOf("$SAS_PATH: protocolRevision 2026-12-23, WP-1.3c, newest is $NEWEST_REVISION"), problems)
    }

    @Test
    fun `reports a file whose loaded case count differs from the index`() {
        val documents = mapOf(SAS_PATH to sasDocument(protocolRevision = NEWEST_REVISION, caseCount = 2))

        val problems = VectorCopySelfCheck(vectorSource(everySetIndexLines(), documents)).problems()

        assertEquals(listOf("$SAS_PATH: 2 cases loaded, 1 in the file"), problems)
    }

    @Test
    fun `reports a vector set without any file`() {
        val indexLines = everySetIndexLines().filterNot { line -> line.startsWith("trace/") }

        val problems = VectorCopySelfCheck(vectorSource(indexLines)).problems()

        assertEquals(listOf("no vector file for the set trace"), problems)
    }

    @Test
    fun `reports a file in a folder without a loader`() {
        val indexLines = everySetIndexLines() + "unknown/extra.json\t1"

        val problems = VectorCopySelfCheck(vectorSource(indexLines)).problems()

        assertEquals(listOf("unknown/extra.json: no loader for the folder unknown"), problems)
    }

    @Test
    fun `reports a file that does not match the format of its set`() {
        val documents = mapOf(SAS_PATH to """{"vectorSet": "sasCodes", "protocolRevision": "$NEWEST_REVISION"}""")

        val problems = VectorCopySelfCheck(vectorSource(everySetIndexLines(), documents)).problems()

        assertEquals(listOf("$SAS_PATH: member cases is missing"), problems)
    }

    @Test
    fun `reports a file that the source cannot read`() {
        val documents = mapOf(SAS_PATH to "{")

        val problems = VectorCopySelfCheck(vectorSource(everySetIndexLines(), documents)).problems()

        assertEquals(listOf("$SAS_PATH: unexpected end of input at character 1"), problems)
    }

    private fun everySetIndexLines(): List<String> =
        VectorSet.entries.map { vectorSet ->
            val fileName = if (vectorSet == VectorSet.RELIABILITY) "sequence.json" else "cases.json"
            "${vectorSet.folderName}/$fileName\t1"
        }

    private fun vectorSource(
        indexLines: List<String>,
        documents: Map<String, String> = emptyMap(),
    ): VectorSource =
        object : VectorSource {
            override fun readIndexText(): String = indexLines.joinToString(separator = "\n")

            override fun readProtocolSpecificationText(): String =
                """
                ## 13. Revision history

                - $NEWEST_REVISION (security review): newest entry.
                """.trimIndent()

            override fun readVectorDocument(relativePath: String): JsonObject {
                val documentText = documents[relativePath] ?: defaultDocument(relativePath)
                return JsonReader.read(StringReader(documentText)) as? JsonObject
                    ?: throw VectorFormatException("$relativePath is not an object")
            }
        }

    private fun defaultDocument(relativePath: String): String =
        if (relativePath.startsWith("reliability/")) {
            """
            {"vectorSet": "reliability", "protocolRevision": "$NEWEST_REVISION", "name": "sequence", "role": "sender",
             "configuration": {}, "tableRows": [], "steps": [{"input": {}, "expectedOutputs": []}]}
            """.trimIndent()
        } else {
            """{"vectorSet": "set", "protocolRevision": "$NEWEST_REVISION", "cases": [${universalCase()}]}"""
        }

    private fun sasDocument(
        protocolRevision: String,
        caseCount: Int,
    ): String {
        val cases = List(caseCount) { universalCase() }.joinToString(separator = ", ")
        return """{"vectorSet": "sasCodes", "protocolRevision": "$protocolRevision", "cases": [$cases]}"""
    }

    private fun universalCase(): String =
        """
        {"name": "case", "expected": "valid", "entrySizeBytes": 0, "transferIdentifier": "transfer",
         "journal": {}, "expectedPages": [], "setup": {}, "steps": [],
         "kind": "singleLine", "input": "text", "cleaned": "text"}
        """.trimIndent()

    private companion object {
        const val NEWEST_REVISION = "2026-12-24, FU-85"
        const val SAS_PATH = "sas/cases.json"
    }
}
