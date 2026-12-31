package com.revik.wdt.session.opened

import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.EstablishedHandshake
import com.revik.wdt.session.handshake.NeverBlockedDispatcher
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelChildren
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlin.coroutines.cancellation.CancellationException

private const val QUEUE_CAPACITY = 16
private const val INBOUND_QUEUE_CAPACITY_OF_A_STRANGER = 1

internal class OpenSession private constructor(
    private val handshake: EstablishedHandshake,
    private val blockingDispatcher: CoroutineDispatcher,
    private val watchdogDispatcher: NeverBlockedDispatcher,
    clock: MonotonicClock,
    decrypt: (ByteArray) -> Int,
) {
    private val outbound = Channel<ByteArray>(QUEUE_CAPACITY)
    private val isStranger = handshake.role.isFacingAStranger(handshake.admission)
    private val inbound = Channel<Record>(if (isStranger) INBOUND_QUEUE_CAPACITY_OF_A_STRANGER else QUEUE_CAPACITY)
    private val ending = SessionEnding(handshake.connection, outbound, inbound)
    private val watch = SessionWatch(clock)
    private val reader =
        SessionReader
            .builder()
            .connection(handshake.connection)
            .decrypt(decrypt)
            .watch(watch)
            .ending(ending)
            .outbound(outbound)
            .inbound(inbound)
            .build()
    private val writer =
        SessionWriter
            .builder()
            .connection(handshake.connection)
            .cipher(handshake.ciphers.sendingCipher)
            .watch(watch)
            .ending(ending)
            .outbound(outbound)
            .build()
    private val released = Job()

    suspend fun send(record: Record): SendOutcome {
        val plaintext = RecordCodec.encode(record)
        return try {
            outbound.send(plaintext)
            SendOutcome.QUEUED
        } catch (expectedCancelledQueue: CancellationException) {
            currentCoroutineContext().ensureActive()
            SendOutcome.CLOSED
        }
    }

    fun records(): Flow<SessionInbound> =
        flow {
            try {
                var record = inbound.receiveCatching().getOrNull()
                while (record != null) {
                    if (!ending.isWithdrawn) emit(SessionInbound.Received(record))
                    record = inbound.receiveCatching().getOrNull()
                }
                emit(SessionInbound.Ended(ending.reason.await()))
            } finally {
                close()
            }
        }

    fun setActivity(activity: SessionActivity) = watch.setActivity(activity)

    fun close() = ending.endDroppingReceived(SessionFailure.ClosedLocally)

    suspend fun awaitReleased() = released.join()

    private fun start(scope: CoroutineScope) {
        val session = scope.launch(watchdogDispatcher.dispatcher) { supervise() }
        session.invokeOnCompletion {
            ending.endUnlessEnded()
            ending.abortWithoutThrowing()
            releasingWithoutThrowing(handshake::close)
            released.complete()
        }
    }

    private suspend fun supervise() =
        coroutineScope {
            val reading = launch(blockingDispatcher, CoroutineStart.LAZY) { reader.run() }
            ending.reading = reading
            try {
                reading.start()
                launch(blockingDispatcher) { writer.run() }
                launch { watch.run(ending::end) { outbound.trySend(RecordCodec.encode(Record.Ping)) } }
                ending.reason.await()
            } finally {
                ending.endUnlessEnded()
                currentCoroutineContext().cancelChildren()
            }
        }

    internal class Builder {
        private var handshake: EstablishedHandshake? = null
        private var clock: MonotonicClock? = null
        private var blockingDispatcher: CoroutineDispatcher? = null
        private var watchdogDispatcher: NeverBlockedDispatcher? = null
        private var decrypt: ((ByteArray) -> Int)? = null

        fun handshake(handshake: EstablishedHandshake) = apply { this.handshake = handshake }

        fun clock(clock: MonotonicClock) = apply { this.clock = clock }

        fun blockingDispatcher(blockingDispatcher: CoroutineDispatcher) =
            apply { this.blockingDispatcher = blockingDispatcher }

        fun watchdogDispatcher(watchdogDispatcher: NeverBlockedDispatcher) =
            apply { this.watchdogDispatcher = watchdogDispatcher }

        fun decrypt(decrypt: (ByteArray) -> Int) = apply { this.decrypt = decrypt }

        fun open(scope: CoroutineScope): OpenSession {
            val established = requireNotNull(handshake) { "handshake is required" }
            val watchdog = requireNotNull(watchdogDispatcher) { "watchdogDispatcher is required" }
            require(watchdog.dispatcher !== blockingDispatcher) { "blocking work must not run on the watchdog" }
            val session =
                OpenSession(
                    handshake = established,
                    blockingDispatcher = requireNotNull(blockingDispatcher) { "blockingDispatcher is required" },
                    watchdogDispatcher = watchdog,
                    clock = requireNotNull(clock) { "clock is required" },
                    decrypt =
                        decrypt ?: { frame ->
                            established.ciphers.receivingCipher.decryptInPlace(frame, 0, frame.size)
                        },
                )
            session.start(scope)
            return session
        }
    }

    internal companion object {
        fun builder() = Builder()
    }
}
