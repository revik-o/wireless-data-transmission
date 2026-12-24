package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.VectorFormatException

class VectorCopySelfCheck(
    private val vectorSource: VectorSource = VectorResources,
) {
    fun problems(): List<String> {
        val expectedRevision = ProtocolRevisionReader.newestRevision(vectorSource.readProtocolSpecificationText())
        val indexEntries = VectorIndexEntry.parseIndex(vectorSource.readIndexText())
        val indexedFolderNames = indexEntries.map { indexEntry -> indexEntry.folderName }.toSet()
        val missingSetProblems =
            VectorSet.entries
                .filterNot { vectorSet -> vectorSet.folderName in indexedFolderNames }
                .map { vectorSet -> "no vector file for the set ${vectorSet.folderName}" }
        return missingSetProblems + indexEntries.flatMap { indexEntry -> problemsOf(indexEntry, expectedRevision) }
    }

    private fun problemsOf(
        indexEntry: VectorIndexEntry,
        expectedRevision: String,
    ): List<String> {
        val vectorSet =
            VectorSet.forFolder(indexEntry.folderName)
                ?: return listOf("${indexEntry.relativePath}: no loader for the folder ${indexEntry.folderName}")
        return try {
            val document =
                vectorSet
                    .loaderFor(indexEntry.relativePath)
                    .fromDocument(vectorSource.readVectorDocument(indexEntry.relativePath))
            listOfNotNull(
                revisionProblem(indexEntry, document, expectedRevision),
                caseCountProblem(indexEntry, document),
            )
        } catch (formatException: VectorFormatException) {
            listOf("${indexEntry.relativePath}: ${formatException.message}")
        }
    }

    private fun revisionProblem(
        indexEntry: VectorIndexEntry,
        document: VectorDocument,
        expectedRevision: String,
    ): String? =
        "${indexEntry.relativePath}: protocolRevision ${document.header.protocolRevision}, newest is $expectedRevision"
            .takeIf { document.header.protocolRevision != expectedRevision }

    private fun caseCountProblem(
        indexEntry: VectorIndexEntry,
        document: VectorDocument,
    ): String? =
        "${indexEntry.relativePath}: ${document.caseCount} cases loaded, ${indexEntry.caseCount} in the file"
            .takeIf { document.caseCount != indexEntry.caseCount }
}
