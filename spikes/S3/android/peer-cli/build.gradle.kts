plugins {
    alias(libs.plugins.kotlin.jvm)
    application
}

kotlin {
    jvmToolchain(17)
}

application {
    mainClass.set("com.revik.wdt.spike.s3.peer.PeerCommandLineKt")
    applicationName = "s3-kotlin-peer"
}

dependencies {
    implementation(project(":transfer"))
}
