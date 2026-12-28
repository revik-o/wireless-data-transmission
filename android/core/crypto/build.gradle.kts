plugins {
    id("wdt.kotlin-jvm-module")
}

dependencies {
    implementation(libs.bouncycastle)
    api(project(":core:protocol"))

    testImplementation(project(":core:conformance"))
}
