package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.VectorFormatException

object ProtocolRevisionReader {
    private const val REVISION_HISTORY_HEADING = "## 13. Revision history"
    private const val DATE_GROUP = 1
    private const val WORK_PACKAGE_GROUP = 2
    private val firstRevisionPattern =
        Regex("""^- (\d{4}-\d{2}-\d{2})(?:, ([^:(]+?))?\s*[(:]""", RegexOption.MULTILINE)

    fun newestRevision(specificationText: String): String {
        val history = specificationText.substringAfter(REVISION_HISTORY_HEADING, missingDelimiterValue = "")
        val match =
            firstRevisionPattern.find(history)
                ?: throw VectorFormatException("PROTOCOL.md has no revision history entry")
        val date = match.groupValues[DATE_GROUP]
        val workPackage = match.groups[WORK_PACKAGE_GROUP]?.value
        return if (workPackage == null) date else "$date, $workPackage"
    }
}
