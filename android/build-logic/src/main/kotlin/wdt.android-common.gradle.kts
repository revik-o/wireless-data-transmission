import com.android.build.api.dsl.CommonExtension
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("wdt.static-analysis")
}

val versionCatalog = extensions.getByType<VersionCatalogsExtension>().named("libs")

extensions.configure<CommonExtension> {
    compileSdk {
        version =
            release(37) {
                minorApiLevel = 1
            }
    }
    buildToolsVersion = "36.0.0"
    compileOptions.apply {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    lint.apply {
        abortOnError = true
        warningsAsErrors = true
        checkDependencies = true
        error += setOf("HardcodedText", "NewApi")
    }
    testOptions.unitTests.isIncludeAndroidResources = true
}

extensions.configure<org.jetbrains.kotlin.gradle.dsl.KotlinAndroidProjectExtension> {
    jvmToolchain(17)
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
        allWarningsAsErrors.set(true)
    }
}

dependencies {
    add("testImplementation", versionCatalog.findLibrary("kotlin-test-junit").get())
    add("testImplementation", versionCatalog.findLibrary("junit").get())
    add("testImplementation", versionCatalog.findLibrary("robolectric").get())
    add("testImplementation", versionCatalog.findLibrary("androidx-test-core").get())
}
