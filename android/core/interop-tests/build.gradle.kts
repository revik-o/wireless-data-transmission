plugins {
    id("wdt.kotlin-jvm-unshipped-module")
}

dependencies {
    testImplementation(project(":core:jvm-peer"))
}
