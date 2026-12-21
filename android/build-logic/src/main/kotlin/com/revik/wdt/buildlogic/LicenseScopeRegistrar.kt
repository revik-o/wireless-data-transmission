package com.revik.wdt.buildlogic

import com.github.jk1.license.LicenseReportExtension
import com.github.jk1.license.filter.SpdxLicenseBundleNormalizer
import com.github.jk1.license.render.JsonReportRenderer
import com.github.jk1.license.task.CheckLicensePreparationTask
import com.github.jk1.license.task.CheckLicenseTask
import com.github.jk1.license.task.ReportTask
import org.gradle.api.Project
import org.gradle.api.tasks.TaskProvider
import org.gradle.kotlin.dsl.register
import java.io.File

class LicenseScopeRegistrar(
    private val project: Project,
) {
    fun register(
        scopeName: String,
        configurationNames: List<String>,
        allowedLicensesFile: File,
        scansBuildScript: Boolean = false,
    ): TaskProvider<CheckLicenseTask> {
        val scopeConfiguration = scopeConfiguration(scopeName, configurationNames, allowedLicensesFile, scansBuildScript)
        val preparationTask =
            project.tasks.register<CheckLicensePreparationTask>(taskName("prepare", scopeName)) {
                config = scopeConfiguration
            }
        val reportTask =
            project.tasks.register<ReportTask>(taskName("report", scopeName)) {
                shouldRunAfter(preparationTask)
                config = scopeConfiguration
            }
        return project.tasks.register<CheckLicenseTask>(taskName("check", scopeName)) {
            dependsOn(preparationTask, reportTask)
            config = scopeConfiguration
        }
    }

    private fun scopeConfiguration(
        scopeName: String,
        configurationNames: List<String>,
        allowedLicensesFile: File,
        scansBuildScript: Boolean,
    ): LicenseReportExtension {
        val scopeConfiguration = LicenseReportExtension(project)
        scopeConfiguration.outputDir =
            project.layout.buildDirectory
                .dir("reports/dependency-license/$scopeName")
                .get()
                .asFile.absolutePath
        scopeConfiguration.projects = arrayOf(project)
        scopeConfiguration.buildScriptProjects = if (scansBuildScript) arrayOf(project) else emptyArray()
        scopeConfiguration.excludeGroups = arrayOf("${project.rootProject.name}.*")
        scopeConfiguration.configurations = configurationNames.toTypedArray()
        scopeConfiguration.filters = arrayOf(ScopedLicenseReportFilter(scopeConfiguration), SpdxLicenseBundleNormalizer())
        scopeConfiguration.renderers = arrayOf(JsonReportRenderer("licenses.json", false))
        scopeConfiguration.allowedLicensesFile = allowedLicensesFile
        return scopeConfiguration
    }

    private fun taskName(
        verb: String,
        scopeName: String,
    ): String = "$verb${scopeName.replaceFirstChar { character -> character.uppercase() }}Licenses"
}
