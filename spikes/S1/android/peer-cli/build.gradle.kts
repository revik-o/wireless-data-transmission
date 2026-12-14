plugins {
    alias(libs.plugins.kotlin.jvm)
    application
}

kotlin {
    jvmToolchain(17)
}

application {
    mainClass.set("com.revik.wdt.spike.s1.peer.PeerCommandLineKt")
    applicationName = "s1-kotlin-peer"
}

dependencies {
    implementation(project(":noise"))
}
