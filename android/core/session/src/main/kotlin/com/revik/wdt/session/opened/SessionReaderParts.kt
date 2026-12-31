package com.revik.wdt.session.opened

import kotlinx.coroutines.channels.Channel

internal class SessionQueues(
    val outbound: Channel<ByteArray>,
    val inbound: Channel<SessionInbound>,
)

internal class ReadingChecks(
    val trust: SessionTrust,
    val guard: SessionGuard,
)
