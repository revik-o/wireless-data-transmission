package com.revik.wdt.protocol.record

import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol

enum class SessionKind {
    TRANSFER_STREAM,
    PRESENCE,
    WITHOUT_TRANSFER,
    ;

    fun requireAllows(record: Record) {
        checkProtocol(this == TRANSFER_STREAM || record !is Record.ChunkRecord, ProtocolFailure.PROTOCOL_VIOLATION)
    }
}
