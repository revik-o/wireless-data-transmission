plugins {
    alias(libs.plugins.kotlin.jvm)
    application
}

kotlin {
    jvmToolchain(17)
}

application {
    mainClass.set("com.revik.wdt.spike.s1.verification.VerificationReportKt")
    applicationName = "s1-verification"
}

dependencies {
    api(project(":noise"))
    testImplementation(libs.kotlin.test)
    testImplementation(libs.kotlin.test.junit)
    testImplementation(libs.junit)
}

val peerBinaryPath = layout.projectDirectory.file("../../desktop/target/release/s1-peer").asFile.absolutePath

tasks.test {
    useJUnit()
    exclude("**/crosslanguage/**")
}

tasks.register<Test>("crossLanguageTest") {
    description = "Runs the Kotlin peer against the Rust s1-peer binary"
    group = "verification"
    useJUnit()
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath
    include("**/crosslanguage/**")
    systemProperty("s1.peer.binary", peerBinaryPath)
    outputs.upToDateWhen { false }
}
