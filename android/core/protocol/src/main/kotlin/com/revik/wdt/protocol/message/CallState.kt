package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.WireNamed

enum class CallState(
    override val wireName: String,
) : WireNamed {
    RINGING("ringing"),
    ACTIVE("active"),
    HELD("held"),
    ENDED("ended"),
    MISSED("missed"),
}
