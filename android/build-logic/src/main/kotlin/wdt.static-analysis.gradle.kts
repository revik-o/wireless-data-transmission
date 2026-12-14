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
