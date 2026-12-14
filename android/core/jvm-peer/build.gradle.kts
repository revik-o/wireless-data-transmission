plugins {
    id("wdt.kotlin-jvm-module")
    application
}

application {
    applicationName = "wdt-jvm-peer"
    mainClass.set("com.revik.wdt.jvmpeer.JvmPeerMainKt")
}

tasks.processResources {
    val resourceProperties = mapOf("peerVersion" to project.version.toString())
    inputs.properties(resourceProperties)
    filesMatching("jvm-peer.properties") {
        expand(resourceProperties)
    }
}
