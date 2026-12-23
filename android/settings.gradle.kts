pluginManagement {
    includeBuild("build-logic")
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
    versionCatalogs {
        create("legacyLibs") {
            from(files("gradle/legacyLibs.versions.toml"))
        }
    }
}

rootProject.name = "wdt-android"

include(
    ":core:eventstream",
    ":core:protocol",
    ":core:crypto",
    ":core:session",
    ":core:discovery",
    ":core:transfer",
    ":core:simulation",
    ":core:jvm-peer",
    ":core:clipboard",
    ":core:telephony",
    ":core:interop-tests",
    ":core:conformance",
    ":localization",
    ":design-resources",
    ":data:persistence",
    ":platform",
    ":presentation",
    ":ui-modern",
    ":ui-legacy",
    ":app",
)
