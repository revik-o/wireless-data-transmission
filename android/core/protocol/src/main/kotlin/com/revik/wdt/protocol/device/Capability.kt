package com.revik.wdt.protocol.device

import com.revik.wdt.protocol.WireNamed

enum class Capability(
    override val wireName: String,
) : WireNamed {
    TRANSFER("transfer"),
    CLIPBOARD("clipboard"),
    PRESENCE("presence"),
    CALL_EVENTS("callEvents"),
    CALL_AUDIO_HANDS_FREE("callAudioHandsFree"),
    MESSAGE_EVENTS("messageEvents"),
}
