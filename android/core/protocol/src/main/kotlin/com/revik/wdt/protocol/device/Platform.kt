package com.revik.wdt.protocol.device

import com.revik.wdt.protocol.WireNamed

enum class Platform(
    override val wireName: String,
) : WireNamed {
    ANDROID("android"),
    WINDOWS("windows"),
    LINUX("linux"),
}
