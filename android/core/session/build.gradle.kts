plugins {
    id("wdt.kotlin-jvm-module")
    id("wdt.metro")
}

dependencies {
    api(libs.kotlinx.coroutines.core)
    api(project(":core:protocol"))
    api(project(":core:crypto"))
    api(project(":core:eventstream"))

    testImplementation(project(":core:conformance"))
}
