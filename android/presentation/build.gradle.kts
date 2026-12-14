plugins {
    id("wdt.kotlin-jvm-module")
    id("wdt.metro")
}

dependencies {
    api(project(":core:session"))
    api(libs.kotlinx.coroutines.core)
    testImplementation(libs.kotlinx.coroutines.test)
}
