package com.revik.wdt.session.opened

import com.revik.wdt.protocol.ProtocolTimeouts

internal enum class SessionActivity(
    val pingMilliseconds: Long,
    val silenceMilliseconds: Long,
) {
    IDLE(ProtocolTimeouts.IDLE_PING_MILLISECONDS, ProtocolTimeouts.IDLE_SILENCE_MILLISECONDS),
    TRANSFERRING(ProtocolTimeouts.TRANSFER_PING_MILLISECONDS, ProtocolTimeouts.TRANSFER_SILENCE_MILLISECONDS),
}
