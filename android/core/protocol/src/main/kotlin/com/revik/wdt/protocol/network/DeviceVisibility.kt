package com.revik.wdt.protocol.network

import com.revik.wdt.protocol.WireNamed

enum class DeviceVisibility(
    override val wireName: String,
) : WireNamed {
    EVERYONE("everyone"),
    TRUSTED_ONLY("trustedOnly"),
    HIDDEN("hidden"),
}
