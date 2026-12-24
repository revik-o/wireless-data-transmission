package com.revik.wdt.protocol.device

import com.revik.wdt.protocol.WireNamed

enum class DeviceKind(
    override val wireName: String,
) : WireNamed {
    PHONE("phone"),
    TABLET("tablet"),
    LAPTOP("laptop"),
    DESKTOP("desktop"),
}
