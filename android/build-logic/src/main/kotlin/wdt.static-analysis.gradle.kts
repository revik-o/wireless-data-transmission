plugins {
    id("org.jlleitschuh.gradle.ktlint")
    id("dev.detekt")
}

val versionCatalog = extensions.getByType<VersionCatalogsExtension>().named("libs")

ktlint {
    version.set(versionCatalog.findVersion("ktlint").get().requiredVersion)
}

detekt {
    buildUponDefaultConfig.set(true)
    config.setFrom(rootProject.file("config/detekt/detekt.yml"))
    source.setFrom(files("src"))
    parallel.set(true)
}

val typeResolvedDetektTaskNames = setOf("detektMain", "detektTest")

tasks.matching { task -> task.name == "check" }.configureEach {
    val plainDetektDependencies =
        dependsOn.filter { dependency ->
            dependency is TaskProvider<*> && dependency.name == "detekt"
        }
    setDependsOn(dependsOn - plainDetektDependencies.toSet())
    dependsOn(tasks.matching { task -> task.name in typeResolvedDetektTaskNames })
}
