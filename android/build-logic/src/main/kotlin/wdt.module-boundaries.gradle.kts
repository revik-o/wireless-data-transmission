import org.gradle.api.artifacts.ProjectDependency

val unshippedConventionIdentifier = "wdt.kotlin-jvm-unshipped-module"
val conformanceConventionIdentifier = "wdt.kotlin-jvm-conformance-module"
val coreModulePathPrefix = ":core:"
val applicationModulePath = ":app"
val coreTestConfigurationName = "testImplementation"
val applicationInstrumentedTestConfigurationName = "androidTestImplementation"

fun pathsWithConvention(conventionIdentifier: String): Set<String> =
    allprojects
        .filter { candidate -> candidate.pluginManager.hasPlugin(conventionIdentifier) }
        .map { conventionProject -> conventionProject.path }
        .toSet()

fun unshippedViolations(unshippedPaths: Set<String>): List<String> =
    allprojects
        .filterNot { candidate -> candidate.path in unshippedPaths }
        .flatMap { shipped ->
            shipped.configurations
                .flatMap { configuration -> configuration.allDependencies.withType<ProjectDependency>() }
                .map { dependency -> dependency.path }
                .filter { dependencyPath -> dependencyPath in unshippedPaths }
                .distinct()
                .map { dependencyPath -> "${shipped.path} depends on $dependencyPath" }
        }

fun isAllowedConformanceConsumer(
    consumerPath: String,
    configurationName: String,
): Boolean =
    (consumerPath.startsWith(coreModulePathPrefix) && configurationName == coreTestConfigurationName) ||
        (consumerPath == applicationModulePath && configurationName == applicationInstrumentedTestConfigurationName)

fun conformanceViolations(conformancePaths: Set<String>): List<String> =
    allprojects.flatMap { consumer ->
        consumer.configurations
            .filterNot { configuration -> isAllowedConformanceConsumer(consumer.path, configuration.name) }
            .flatMap { configuration ->
                configuration.dependencies
                    .withType<ProjectDependency>()
                    .map { dependency -> dependency.path }
                    .filter { dependencyPath -> dependencyPath in conformancePaths }
                    .distinct()
                    .map { dependencyPath -> "${consumer.path} ${configuration.name} depends on $dependencyPath" }
            }
    }

gradle.projectsEvaluated {
    val unshippedViolationList = unshippedViolations(pathsWithConvention(unshippedConventionIdentifier))
    if (unshippedViolationList.isNotEmpty()) {
        throw GradleException(
            "Modules that ship must not depend on unshipped modules: ${unshippedViolationList.joinToString("; ")}",
        )
    }
    val conformanceViolationList = conformanceViolations(pathsWithConvention(conformanceConventionIdentifier))
    if (conformanceViolationList.isNotEmpty()) {
        throw GradleException(
            "Only testImplementation of core modules and androidTestImplementation of $applicationModulePath " +
                "may depend on the conformance module: ${conformanceViolationList.joinToString("; ")}",
        )
    }
}
