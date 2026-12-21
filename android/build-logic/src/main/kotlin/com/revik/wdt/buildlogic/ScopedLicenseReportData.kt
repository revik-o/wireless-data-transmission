package com.revik.wdt.buildlogic

import com.github.jk1.license.LicenseReportExtension
import com.github.jk1.license.ProjectData
import com.github.jk1.license.filter.DependencyFilter

class ScopedLicenseReportData(
    source: ProjectData,
    private val scopeConfiguration: LicenseReportExtension,
) : ProjectData() {
    init {
        project = source.project
        configurations = source.configurations
        importedModules = source.importedModules
    }

    override fun getExtension(): Any = scopeConfiguration
}

class ScopedLicenseReportFilter(
    private val scopeConfiguration: LicenseReportExtension,
) : DependencyFilter {
    override fun filter(source: ProjectData): ProjectData = ScopedLicenseReportData(source, scopeConfiguration)
}
