plugins {
    alias(libs.plugins.kotlin.jvm)
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    api(libs.bouncycastle)
    api(libs.kotlinx.coroutines.core)
    testImplementation(libs.kotlin.test)
    testImplementation(libs.kotlin.test.junit)
    testImplementation(libs.junit)
}

val peerBinaryPath = layout.projectDirectory.file("../../desktop/target/release/s3-peer").asFile.absolutePath

tasks.test {
    useJUnit()
    exclude("**/crosslanguage/**")
}

tasks.register<Test>("crossLanguageTest") {
    description = "Runs the Kotlin sender and receiver against the Rust s3-peer binary"
    group = "verification"
    useJUnit()
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath
    include("**/crosslanguage/**")
    systemProperty("s3.peer.binary", peerBinaryPath)
    outputs.upToDateWhen { false }
}
