plugins {
    id("wdt.android-application")
    id("wdt.legacy-pins")
    id("wdt.metro")
}

dependencies {
    implementation(project(":core:session"))
    implementation(project(":presentation"))
    implementation(project(":localization"))
    implementation(project(":platform"))
    implementation(project(":data:persistence"))

    legacyImplementation(project(":ui-legacy"))
    legacyImplementation(legacyLibs.androidx.multidex)
    modernImplementation(project(":ui-modern"))

    testModernImplementation(libs.compose.ui.test.junit4)

    androidTestImplementation(project(":core:session"))
    androidTestImplementation(project(":core:conformance"))
    androidTestImplementation(project(":core:crypto"))
    androidTestImplementation(project(path = ":core:crypto", configuration = "deviceTestElements"))
    androidTestImplementation(libs.kotlin.test.junit)
    androidTestLegacyImplementation(project(":core:eventstream"))
    androidTestLegacyImplementation(legacyLibs.androidx.test.runner)
    androidTestLegacyImplementation(legacyLibs.androidx.test.core)
    androidTestLegacyImplementation(legacyLibs.androidx.test.extension.junit)
    androidTestModernImplementation(libs.androidx.test.runner)
    androidTestModernImplementation(libs.androidx.test.core)
    androidTestModernImplementation(libs.androidx.test.extension.junit)
    androidTestModernImplementation(libs.compose.ui.test.junit4)
}
