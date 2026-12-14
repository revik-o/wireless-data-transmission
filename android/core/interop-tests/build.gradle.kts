plugins {
    id("wdt.kotlin-jvm-module")
}

dependencies {
    testImplementation(project(":core:jvm-peer"))
}
