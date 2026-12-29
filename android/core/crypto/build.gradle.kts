plugins {
    id("wdt.kotlin-jvm-module")
}

dependencies {
    implementation(libs.bouncycastle)
    api(project(":core:protocol"))

    testImplementation(project(":core:conformance"))
}

val deviceTestJar =
    tasks.register<Jar>("deviceTestJar") {
        archiveClassifier.set("device-tests")
        from(sourceSets.test.map { testSourceSet -> testSourceSet.output })
        exclude("**/*HostOnlyTest*")
    }

val deviceTestElements = configurations.consumable("deviceTestElements")

artifacts.add(deviceTestElements.name, deviceTestJar)
