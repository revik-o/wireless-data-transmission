package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.VectorFormatException
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class VectorIndexEntryTest {
    @Test
    fun `parses the relative path the folder and the case count of each line`() {
        val indexLines = listOf("messages/error.json\t12", "reliability/sender-happy-path.json\t14", "")
        val indexText = indexLines.joinToString(separator = "\n")

        val indexEntries = VectorIndexEntry.parseIndex(indexText)

        assertEquals(
            listOf("messages/error.json", "reliability/sender-happy-path.json"),
            indexEntries.map { entry -> entry.relativePath },
        )
        assertEquals(listOf("messages", "reliability"), indexEntries.map { entry -> entry.folderName })
        assertEquals(listOf(12, 14), indexEntries.map { entry -> entry.caseCount })
    }

    @Test
    fun `rejects a line without a case count`() {
        assertFailsWith<VectorFormatException> { VectorIndexEntry.parseIndex("messages/error.json\n") }
    }

    @Test
    fun `rejects a line with a case count that is not a number`() {
        assertFailsWith<VectorFormatException> { VectorIndexEntry.parseIndex("messages/error.json\tmany\n") }
    }
}
