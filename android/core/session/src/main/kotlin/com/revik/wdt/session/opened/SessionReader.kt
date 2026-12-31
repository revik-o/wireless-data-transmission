package com.revik.wdt.session.opened

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ReceivedControlMessage
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.sessionFailureOf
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
    queues: SessionQueues,
    checks: ReadingChecks,
) {
    private val outbound = queues.outbound
    private val inbound = queues.inbound
    private val trust = checks.trust
    private val guard = checks.guard
    private val answers = SessionAnswers(outbound, watch)
    private val frames = FrameReader(connection, ::requireStillOpen)

    suspend fun run() {
        val thrown = runCatching { readUntilEnded() }.exceptionOrNull() ?: return
        currentCoroutineContext().ensureActive()
        ending.end(sessionFailureOf(thrown))
    }

    private suspend fun readUntilEnded(): Nothing {
        while (true) {
            val frame = frames.readFrame(transportFrameLengths, violation)
            watch.silence.restart()
            val length = decrypt(frame)
            if (trust.endsSessionIfRemoved()) throw SessionException(SessionFailure.ClosedLocally)
            receive(RecordCodec.decode(frame, 0, length))
        }
    }

    private suspend fun receive(record: Record) {
        when (record) {
            Record.Ping -> {
                outbound.trySend(RecordCodec.encode(Record.Pong))
            }

            Record.Pong -> {}

            is Record.ChunkRecord -> {
                guard.requireAllows(record)
                deliver(SessionInbound.Chunk(record))
            }

            is Record.ControlMessage -> {
                receive(ControlMessageDecoder.decode(record.bodyArray, record.bodyOffset, record.bodyLength))
            }
        }
    }

    private suspend fun receive(received: ReceivedControlMessage) {
        when (received) {
            is ReceivedControlMessage.Valid -> {
                place(received.message)
            }

            ReceivedControlMessage.UnsupportedType -> {
                answers.answer(ErrorCode.UNSUPPORTED_MESSAGE_TYPE)
            }

            is ReceivedControlMessage.Malformed -> {
                val error = received.handledAsError
                if (error == null) refuseMalformed(received.transferIdentifier) else place(error)
            }
        }
    }

    private suspend fun place(message: ControlMessage) {
        when (val verdict = guard.judge(message)) {
            Verdict.Deliver -> {
                if (guard.boundTransfer != null) watch.bindingCompleted()
                deliver(SessionInbound.Message(message))
            }

            Verdict.Ignore -> {}

            is Verdict.Answer -> {
                answers.answer(verdict.errorCode)
            }

            is Verdict.Refuse -> {
                ending.end(SessionFailure.RefusedLocally(verdict.errorCode))
                throw SessionException(SessionFailure.ClosedLocally)
            }
        }
    }

    private suspend fun refuseMalformed(transferIdentifier: TransferIdentifier?) {
        val bound = transferIdentifier?.takeIf { identifier -> identifier == guard.boundTransfer }
        answers.answer(ErrorCode.MALFORMED_MESSAGE, bound)
        if (bound != null) deliver(SessionInbound.MalformedTransferMessage(bound))
    }

    private suspend fun deliver(item: SessionInbound) {
        if (inbound.trySend(item).isFailure) {
            watch.silence.blockDelivery()
            watch.overdue()?.let(ending::end)
            inbound.send(item)
        }
        watch.silence.restart()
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
        private var queues: SessionQueues? = null
        private var checks: ReadingChecks? = null

        fun connection(connection: ByteConnection) = apply { this.connection = connection }

        fun decrypt(decrypt: (ByteArray) -> Int) = apply { this.decrypt = decrypt }

        fun watch(watch: SessionWatch) = apply { this.watch = watch }

        fun ending(ending: SessionEnding) = apply { this.ending = ending }

        fun queues(queues: SessionQueues) = apply { this.queues = queues }

        fun checks(checks: ReadingChecks) = apply { this.checks = checks }

        fun build() =
            SessionReader(
                connection = requireNotNull(connection) { "connection is required" },
                decrypt = requireNotNull(decrypt) { "decrypt is required" },
                watch = requireNotNull(watch) { "watch is required" },
                ending = requireNotNull(ending) { "ending is required" },
                queues = requireNotNull(queues) { "queues is required" },
                checks = requireNotNull(checks) { "checks is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
