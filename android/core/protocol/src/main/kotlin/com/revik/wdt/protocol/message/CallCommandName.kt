package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.WireNamed

enum class CallCommandName(
    override val wireName: String,
) : WireNamed {
    ANSWER("answer"),
    DECLINE("decline"),
    REPLY_WITH_MESSAGE("replyWithMessage"),
}
