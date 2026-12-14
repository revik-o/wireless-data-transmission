package com.revik.wdt.jvmpeer

import java.util.Properties

object JvmPeerVersion {
    val current: String by lazy { loadCurrent() }

    private fun loadCurrent(): String {
        val properties = Properties()
        val resourceStream =
            checkNotNull(JvmPeerVersion::class.java.getResourceAsStream("/jvm-peer.properties")) {
                "jvm-peer.properties is missing from the classpath"
            }
        resourceStream.use { stream -> properties.load(stream) }
        return checkNotNull(properties.getProperty("peerVersion")) { "peerVersion is missing" }
    }
}
