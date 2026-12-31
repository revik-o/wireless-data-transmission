package com.revik.wdt.session.opened

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.sessionFailureOf
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

private val transportFrameLengths =
    ProtocolLimits.MINIMUM_TRANSPORT_FRAME_BYTES..ProtocolLimits.MAXIMUM_TRANSPORT_FRAME_BYTES
private val violation = SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION)

internal class SessionReader private constructor(
    connection: ByteConnection,
    private val decrypt: (ByteArray) -> Int,
    private val watch: SessionWatch,
    private val ending: SessionEnding,
    private val outbound: Channel<ByteArray>,
    private val inbound: Channel<Record>,
) {
    private val frames = FrameReader(connection, ::requireStillOpen)

    suspend fun run() {
        val thrown = runCatching { readUntilEnded() }.exceptionOrNull() ?: return
        currentCoroutineContext().ensureActive()
        ending.end(sessionFailureOf(thrown))
    }

    private suspend fun readUntilEnded(): Nothing {
        while (true) {
            when (val record = nextRecord()) {
                Record.Ping -> outbound.trySend(RecordCodec.encode(Record.Pong))
                Record.Pong -> Unit
                else -> deliver(record)
            }
        }
    }

    private fun nextRecord(): Record {
        val frame = frames.readFrame(transportFrameLengths, violation)
        watch.restartSilence()
        val length = decrypt(frame)
        return RecordCodec.decode(frame, 0, length)
    }

    private suspend fun deliver(record: Record) {
        if (inbound.trySend(record).isFailure) {
            watch.pauseSilence()
            watch.overdue()?.let(ending::end)
            inbound.send(record)
        }
        watch.restartSilence()
    }

    private fun requireStillOpen() {
        watch.overdue()?.let(ending::end)
        if (ending.reason.isCompleted) throw SessionException(SessionFailure.ClosedLocally)
    }

    class Builder {
        private var connection: ByteConnection? = null
        private var decrypt: ((ByteArray) -> Int)? = null
        private var watch: SessionWatch? = null
        private var ending: SessionEnding? = null
        private var outbound: Channel<ByteArray>? = null
        private var inbound: Channel<Record>? = null

        fun connection(connection: ByteConnection) = apply { this.connection = connection }

        fun decrypt(decrypt: (ByteArray) -> Int) = apply { this.decrypt = decrypt }

        fun watch(watch: SessionWatch) = apply { this.watch = watch }

        fun ending(ending: SessionEnding) = apply { this.ending = ending }

        fun outbound(outbound: Channel<ByteArray>) = apply { this.outbound = outbound }

        fun inbound(inbound: Channel<Record>) = apply { this.inbound = inbound }

        fun build() =
            SessionReader(
                connection = requireNotNull(connection) { "connection is required" },
                decrypt = requireNotNull(decrypt) { "decrypt is required" },
                watch = requireNotNull(watch) { "watch is required" },
                ending = requireNotNull(ending) { "ending is required" },
                outbound = requireNotNull(outbound) { "outbound is required" },
                inbound = requireNotNull(inbound) { "inbound is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
