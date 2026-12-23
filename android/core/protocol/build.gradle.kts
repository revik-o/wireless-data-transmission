plugins {
    id("wdt.kotlin-jvm-module")
}

dependencies {
    implementation(libs.bouncycastle)

    testImplementation(project(":core:conformance"))
}
