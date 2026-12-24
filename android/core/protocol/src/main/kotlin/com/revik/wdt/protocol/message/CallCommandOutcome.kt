package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.WireNamed

enum class CallCommandOutcome(
    override val wireName: String,
) : WireNamed {
    DONE("done"),
    UNSUPPORTED("unsupported"),
    FAILED("failed"),
}
