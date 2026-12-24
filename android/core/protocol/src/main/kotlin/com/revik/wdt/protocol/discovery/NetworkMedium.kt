package com.revik.wdt.protocol.discovery

import com.revik.wdt.protocol.WireNamed

enum class NetworkMedium(
    override val wireName: String,
) : WireNamed {
    WIFI("wifi"),
    ETHERNET("ethernet"),
    UNKNOWN("unknown"),
}
