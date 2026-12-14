plugins {
    id("wdt.kotlin-jvm-module")
    id("wdt.metro")
}

dependencies {
    api(libs.kotlinx.coroutines.core)
    api(project(":core:protocol"))
}
