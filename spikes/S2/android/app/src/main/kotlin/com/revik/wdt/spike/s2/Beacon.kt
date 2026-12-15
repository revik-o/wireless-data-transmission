package com.revik.wdt.spike.s2

data class Beacon(
    val deviceName: String,
    val fingerprint: String,
    val tcpPort: Int,
)
