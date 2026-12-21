import com.revik.wdt.buildlogic.LicenseScopeRegistrar

val shippedConfigurationNames = listOf("legacyReleaseRuntimeClasspath", "modernReleaseRuntimeClasspath")
val shippedProjectPath = ":app"
val licensePolicyDirectory = rootProject.layout.projectDirectory.dir("config/licenses")
val registrar = LicenseScopeRegistrar(project)

registrar.register(
    scopeName = "shipped",
    configurationNames = shippedConfigurationNames,
    allowedLicensesFile = licensePolicyDirectory.file("shipped-licenses.json").asFile,
)
registrar.register(
    scopeName = "buildAndTest",
    configurationNames = emptyList(),
    allowedLicensesFile = licensePolicyDirectory.file("build-and-test-licenses.json").asFile,
    scansBuildScript = project == rootProject,
)

if (project.path == shippedProjectPath) {
    tasks.named("reportShippedLicenses") {
        doFirst {
            val missingConfigurationNames = shippedConfigurationNames - configurations.names
            if (missingConfigurationNames.isNotEmpty()) {
                throw GradleException(
                    "$shippedProjectPath lacks the shipped classpaths $missingConfigurationNames; " +
                        "the shipped license check would scan nothing",
                )
            }
        }
    }
}
