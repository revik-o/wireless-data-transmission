import com.android.build.api.dsl.ApplicationExtension

plugins {
    id("com.android.application")
}

extensions.configure<ApplicationExtension> {
    namespace = "com.revik.wdt.spike.s1"
    compileSdk {
        version =
            release(37) {
                minorApiLevel = 1
            }
    }
    buildToolsVersion = "36.0.0"
    defaultConfig {
        applicationId = "com.revik_o.wdt.spike.s1"
        minSdk = 19
        targetSdk = 37
        versionCode = 1
        versionName = "0.0.0"
        multiDexEnabled = true
        multiDexKeepProguard = file("multidex-keep.pro")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(project(":noise"))
    implementation(libs.androidx.multidex)
    implementation(libs.androidx.tracing)
    androidTestImplementation(project(":verification"))
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.core)
    androidTestImplementation(libs.androidx.test.extension.junit)
    androidTestImplementation(libs.kotlin.test)
    androidTestImplementation(libs.kotlin.test.junit)
}
