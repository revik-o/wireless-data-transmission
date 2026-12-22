plugins {
    id("wdt.android-library")
    id("wdt.compose")
    id("wdt.metro")
}

android {
    namespace = "com.revik.wdt.uimodern"
    defaultConfig {
        minSdk = 24
    }
}

dependencies {
    api(project(":localization"))
    api(project(":design-resources"))
    api(libs.androidx.activity)
    implementation(libs.androidx.core)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.navigation3.runtime)
    implementation(libs.navigation3.ui)
    implementation(libs.kotlinx.coroutines.android)

    testImplementation(libs.compose.ui.test.junit4)
    debugImplementation(libs.compose.ui.test.manifest)
}
