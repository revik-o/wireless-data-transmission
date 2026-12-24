package com.revik.wdt.protocol.discovery

import com.revik.wdt.protocol.WireNamed

enum class WifiBand(
    override val wireName: String,
) : WireNamed {
    TWO_POINT_FOUR_GIGAHERTZ("2.4GHz"),
    FIVE_GIGAHERTZ("5GHz"),
    SIX_GIGAHERTZ("6GHz"),
}
