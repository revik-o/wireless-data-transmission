package com.revik.wdt.protocol.network

enum class DeviceVisibility(
    val wireName: String,
) {
    EVERYONE("everyone"),
    TRUSTED_ONLY("trustedOnly"),
    HIDDEN("hidden"),
}
