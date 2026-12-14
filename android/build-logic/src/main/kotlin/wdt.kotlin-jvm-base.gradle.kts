import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("org.jetbrains.kotlin.jvm")
    id("wdt.static-analysis")
}

val versionCatalog = extensions.getByType<VersionCatalogsExtension>().named("libs")

kotlin {
    jvmToolchain(17)
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
        allWarningsAsErrors.set(true)
    }
}

dependencies {
    testImplementation(versionCatalog.findLibrary("kotlin-test").get())
    testImplementation(versionCatalog.findLibrary("junit").get())
}

tasks.withType<Test>().configureEach {
    useJUnit()
}
