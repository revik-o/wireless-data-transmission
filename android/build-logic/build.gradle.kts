import org.gradle.process.CommandLineArgumentProvider
import org.jlleitschuh.gradle.ktlint.tasks.BaseKtLintCheckTask
import org.jlleitschuh.gradle.ktlint.tasks.KtLintFormatTask
import java.io.File

plugins {
    `kotlin-dsl`
    alias(libs.plugins.ktlint)
}

ktlint {
    version.set(libs.versions.ktlint.get())
}

kotlin {
    jvmToolchain(21)
}

dependencies {
    implementation(libs.android.gradle.plugin)
    implementation(libs.kotlin.gradle.plugin)
    implementation(libs.compose.compiler.gradle.plugin)
    implementation(libs.metro.gradle.plugin)
    implementation(libs.detekt.gradle.plugin)
    implementation(libs.ktlint.gradle.plugin)
    implementation(libs.animalsniffer.gradle.plugin)
    implementation(libs.license.report.gradle.plugin)

    testImplementation(gradleTestKit())
    testImplementation(libs.kotlin.test)
    testImplementation(libs.junit)
}

class TestKitLocations(
    @get:InputFile @get:PathSensitive(PathSensitivity.NONE) val versionCatalogFile: File,
    @get:Internal val gradleUserHomeDirectory: File,
    @get:InputDirectory @get:PathSensitive(PathSensitivity.RELATIVE) val licensePolicyDirectory: File,
    @get:InputFile @get:PathSensitive(PathSensitivity.NONE) val detektConfigurationFile: File,
    @get:InputDirectory @get:PathSensitive(PathSensitivity.RELATIVE) val protocolSourceDirectory: File,
    @get:InputDirectory @get:PathSensitive(PathSensitivity.RELATIVE) val cryptoSourceDirectory: File,
    @get:Internal val coreDirectory: File,
    @get:InputFiles @get:PathSensitive(PathSensitivity.RELATIVE) val coreMainSources: FileCollection,
) : CommandLineArgumentProvider {
    override fun asArguments(): Iterable<String> =
        listOf(
            "-Dwdt.versionCatalogFile=${versionCatalogFile.absolutePath}",
            "-Dwdt.gradleUserHomeDirectory=${gradleUserHomeDirectory.absolutePath}",
            "-Dwdt.licensePolicyDirectory=${licensePolicyDirectory.absolutePath}",
            "-Dwdt.detektConfigurationFile=${detektConfigurationFile.absolutePath}",
            "-Dwdt.protocolSourceDirectory=${protocolSourceDirectory.absolutePath}",
            "-Dwdt.cryptoSourceDirectory=${cryptoSourceDirectory.absolutePath}",
            "-Dwdt.coreDirectory=${coreDirectory.absolutePath}",
        )
}

tasks.test {
    useJUnit()
    jvmArgumentProviders.add(
        TestKitLocations(
            versionCatalogFile = layout.projectDirectory.file("../gradle/libs.versions.toml").asFile,
            gradleUserHomeDirectory = gradle.gradleUserHomeDir,
            licensePolicyDirectory = layout.projectDirectory.dir("../config/licenses").asFile,
            detektConfigurationFile = layout.projectDirectory.file("../config/detekt/detekt.yml").asFile,
            protocolSourceDirectory = layout.projectDirectory.dir("../core/protocol/src/main").asFile,
            cryptoSourceDirectory = layout.projectDirectory.dir("../core/crypto/src/main").asFile,
            coreDirectory = layout.projectDirectory.dir("../core").asFile,
            coreMainSources = fileTree("../core") { include("*/src/main/**") },
        ),
    )
}

tasks.named<BaseKtLintCheckTask>("runKtlintCheckOverMainSourceSet") {
    setSource(fileTree("src/main/kotlin") { include("**/*.kts") })
}

tasks.named<KtLintFormatTask>("runKtlintFormatOverMainSourceSet") {
    setSource(fileTree("src/main/kotlin") { include("**/*.kts") })
}
