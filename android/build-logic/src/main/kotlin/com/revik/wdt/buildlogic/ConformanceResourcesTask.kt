package com.revik.wdt.buildlogic

import groovy.json.JsonSlurper
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import java.io.File

abstract class ConformanceResourcesTask : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val vectorDirectory: DirectoryProperty

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val protocolSpecificationFile: RegularFileProperty

    @get:OutputDirectory
    abstract val resourceDirectory: DirectoryProperty

    @TaskAction
    fun copyResources() {
        val packageDirectory = resourceDirectory.get().asFile.resolve(RESOURCE_PACKAGE_PATH)
        resourceDirectory.get().asFile.deleteRecursively()
        val vectorTargetDirectory = packageDirectory.resolve(VECTOR_FOLDER_NAME)
        val sourceDirectory = vectorDirectory.get().asFile
        val indexLines =
            vectorFiles(sourceDirectory).map { vectorFile ->
                val relativePath = vectorFile.relativeTo(sourceDirectory).invariantSeparatorsPath
                vectorFile.copyTo(vectorTargetDirectory.resolve(relativePath))
                "$relativePath\t${caseCount(vectorFile)}"
            }
        check(indexLines.isNotEmpty()) { "No vector files in $sourceDirectory" }
        packageDirectory.resolve(INDEX_FILE_NAME).writeText(indexLines.joinToString(separator = "\n", postfix = "\n"))
        protocolSpecificationFile.get().asFile.copyTo(packageDirectory.resolve(PROTOCOL_SPECIFICATION_FILE_NAME))
    }

    private fun vectorFiles(sourceDirectory: File): List<File> =
        sourceDirectory
            .walkTopDown()
            .filter { candidate -> candidate.isFile && candidate.extension == "json" }
            .sortedBy { vectorFile -> vectorFile.relativeTo(sourceDirectory).invariantSeparatorsPath }
            .toList()

    private fun caseCount(vectorFile: File): Int {
        val document = JsonSlurper().parse(vectorFile) as Map<*, *>
        val cases = document[CASES_MEMBER] ?: document[STEPS_MEMBER]
        check(cases is List<*>) { "$vectorFile has neither $CASES_MEMBER nor $STEPS_MEMBER" }
        return cases.size
    }

    private companion object {
        const val RESOURCE_PACKAGE_PATH = "com/revik/wdt/conformance"
        const val VECTOR_FOLDER_NAME = "vectors"
        const val INDEX_FILE_NAME = "vector-index.tsv"
        const val PROTOCOL_SPECIFICATION_FILE_NAME = "PROTOCOL.md"
        const val CASES_MEMBER = "cases"
        const val STEPS_MEMBER = "steps"
    }
}
