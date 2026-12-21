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
) : CommandLineArgumentProvider {
    override fun asArguments(): Iterable<String> =
        listOf(
            "-Dwdt.versionCatalogFile=${versionCatalogFile.absolutePath}",
            "-Dwdt.gradleUserHomeDirectory=${gradleUserHomeDirectory.absolutePath}",
            "-Dwdt.licensePolicyDirectory=${licensePolicyDirectory.absolutePath}",
        )
}

tasks.test {
    useJUnit()
    jvmArgumentProviders.add(
        TestKitLocations(
            versionCatalogFile = layout.projectDirectory.file("../gradle/libs.versions.toml").asFile,
            gradleUserHomeDirectory = gradle.gradleUserHomeDir,
            licensePolicyDirectory = layout.projectDirectory.dir("../config/licenses").asFile,
        ),
    )
}

tasks.named<BaseKtLintCheckTask>("runKtlintCheckOverMainSourceSet") {
    setSource(fileTree("src/main/kotlin") { include("**/*.kts") })
}

tasks.named<KtLintFormatTask>("runKtlintFormatOverMainSourceSet") {
    setSource(fileTree("src/main/kotlin") { include("**/*.kts") })
}
