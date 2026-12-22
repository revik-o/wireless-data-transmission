plugins {
    id("wdt.android-library")
    id("wdt.legacy-pins")
    id("wdt.metro")
}

android {
    namespace = "com.revik.wdt.uilegacy"
}

dependencies {
    api(project(":localization"))
    api(project(":design-resources"))
    api(legacyLibs.androidx.appcompat)
    implementation(legacyLibs.androidx.activity)
    implementation(legacyLibs.androidx.lifecycle.runtime.ktx)
    implementation(libs.kotlinx.coroutines.android)
}
