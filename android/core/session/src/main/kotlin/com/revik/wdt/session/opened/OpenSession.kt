package com.revik.wdt.session.opened

import com.revik.wdt.protocol.ProtocolTimeouts
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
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
    decrypt: (ByteArray) -> Int,
) {
    private val outbound = Channel<ByteArray>(QUEUE_CAPACITY)
    private val isStranger = handshake.role.isFacingAStranger(handshake.admission)
    private val inbound =
        Channel<SessionInbound>(if (isStranger) INBOUND_QUEUE_CAPACITY_OF_A_STRANGER else QUEUE_CAPACITY)
    private val ending = SessionEnding(handshake.connection, outbound, inbound)
    private val trust = SessionTrust(handshake, ending)
    private val guard = SessionGuard(handshake)
    private val bindingEndsAt =
        (handshake.deviceHelloExchangedAtMilliseconds + ProtocolTimeouts.UNKNOWN_SESSION_BINDING_MILLISECONDS)
            .takeIf { instant -> isStranger }
    private val watch = SessionWatch(handshake.clock, bindingEndsAt)
    private val reader =
        SessionReader
            .builder()
            .connection(handshake.connection)
            .decrypt(decrypt)
            .watch(watch)
            .ending(ending)
            .queues(SessionQueues(outbound, inbound))
            .checks(ReadingChecks(trust, guard))
            .build()
    private val writer =
        SessionWriter
            .builder()
            .connection(handshake.connection)
            .cipher(handshake.ciphers.sendingCipher)
            .watch(watch)
            .ending(ending)
            .outbound(outbound)
            .trust(trust)
            .build()
    private val released = Job()

    val isTrustRemoved: Boolean get() = trust.isRemoved

    suspend fun send(message: ControlMessage): SendOutcome {
        if (!guard.permitsSending(message)) return SendOutcome.REFUSED
        val plaintext = RecordCodec.encode(Record.ControlMessage(ControlMessageEncoder.encode(message)))
        return if (guard.takesIntoUse(message)) queue(plaintext) else SendOutcome.REFUSED
    }

    suspend fun send(record: Record.ChunkRecord): SendOutcome =
        if (guard.permitsSendingChunks()) queue(RecordCodec.encode(record)) else SendOutcome.REFUSED

    private suspend fun queue(plaintext: ByteArray): SendOutcome =
        try {
            outbound.send(plaintext)
            SendOutcome.QUEUED
        } catch (expectedCancelledQueue: CancellationException) {
            currentCoroutineContext().ensureActive()
            SendOutcome.CLOSED
        }

    fun records(): Flow<SessionInbound> =
        flow {
            try {
                var item = inbound.receiveCatching().getOrNull()
                while (item != null) {
                    trust.endsSessionIfRemoved()
                    if (!ending.isWithdrawn) emit(item)
                    item = inbound.receiveCatching().getOrNull()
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
        val session = scope.launch(watchdogDispatcher.dispatcher) { superviseWithoutThrowing() }
        session.invokeOnCompletion {
            ending.endUnlessEnded()
            ending.abortWithoutThrowing()
            releasingWithoutThrowing(handshake::close)
            released.complete()
        }
    }

    private suspend fun superviseWithoutThrowing() {
        try {
            supervise()
        } catch (ignoredFailureAfterWhichTheSessionHasEnded: Throwable) {
        }
    }

    private suspend fun supervise() =
        coroutineScope {
            val reading = launch(blockingDispatcher, CoroutineStart.LAZY) { reader.run() }
            ending.reading = reading
            try {
                launch(start = CoroutineStart.UNDISPATCHED) { trust.watch() }
                trust.endsSessionIfRemoved()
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
        private var blockingDispatcher: CoroutineDispatcher? = null
        private var watchdogDispatcher: NeverBlockedDispatcher? = null
        private var decrypt: ((ByteArray) -> Int)? = null

        fun handshake(handshake: EstablishedHandshake) = apply { this.handshake = handshake }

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
