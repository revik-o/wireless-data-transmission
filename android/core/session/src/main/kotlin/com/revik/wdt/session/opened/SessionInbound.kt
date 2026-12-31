package com.revik.wdt.session.opened

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure

internal sealed interface SessionInbound {
    class Message(
        val message: ControlMessage,
    ) : SessionInbound

    class Chunk(
        val record: Record.ChunkRecord,
    ) : SessionInbound

    data class MalformedTransferMessage(
        val transferIdentifier: TransferIdentifier,
    ) : SessionInbound

    data class Ended(
        val reason: SessionFailure,
    ) : SessionInbound
}
