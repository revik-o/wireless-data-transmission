import org.gradle.api.artifacts.ProjectDependency

val unshippedConventionIdentifier = "wdt.kotlin-jvm-unshipped-module"

gradle.projectsEvaluated {
    val unshippedPaths =
        allprojects
            .filter { candidate -> candidate.pluginManager.hasPlugin(unshippedConventionIdentifier) }
            .map { unshipped -> unshipped.path }
            .toSet()
    val violations =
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
    if (violations.isNotEmpty()) {
        throw GradleException(
            "Modules that ship must not depend on unshipped modules: ${violations.joinToString("; ")}",
        )
    }
}
