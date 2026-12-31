package com.revik.wdt.session.opened

import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure

internal sealed interface SessionInbound {
    class Received(
        val record: Record,
    ) : SessionInbound

    data class Ended(
        val reason: SessionFailure,
    ) : SessionInbound
}
