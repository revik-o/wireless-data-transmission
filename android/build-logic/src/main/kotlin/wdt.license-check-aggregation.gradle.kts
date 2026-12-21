val checkTaskNames = setOf("checkShippedLicenses", "checkBuildAndTestLicenses")

allprojects {
    pluginManager.apply("wdt.license-check")
}

tasks.register("checkLicenses") {
    group = "verification"
    description = "Checks the shipped classpaths and every other configuration against the license policy"
    dependsOn(
        provider {
            allprojects.flatMap { candidate -> candidate.tasks.matching { task -> task.name in checkTaskNames } }
        },
    )
}
