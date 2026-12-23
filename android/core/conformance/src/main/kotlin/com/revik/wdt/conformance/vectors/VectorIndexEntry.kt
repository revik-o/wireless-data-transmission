package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.VectorFormatException

class VectorIndexEntry(
    val relativePath: String,
    val caseCount: Int,
) {
    val folderName: String get() = relativePath.substringBefore('/')

    companion object {
        private const val FIELD_SEPARATOR = '\t'

        fun parseIndex(indexText: String): List<VectorIndexEntry> =
            indexText.lines().filter { line -> line.isNotEmpty() }.map { line -> parseLine(line) }

        private fun parseLine(line: String): VectorIndexEntry {
            val fields = line.split(FIELD_SEPARATOR)
            val caseCount = fields.getOrNull(1)?.toIntOrNull()
            if (fields.size != 2 || caseCount == null) {
                throw VectorFormatException("invalid vector index line '$line'")
            }
            return VectorIndexEntry(relativePath = fields[0], caseCount = caseCount)
        }
    }
}
