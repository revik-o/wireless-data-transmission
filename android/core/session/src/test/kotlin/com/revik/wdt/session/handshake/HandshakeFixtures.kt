package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoException
import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.InitiatorHandshake
import com.revik.wdt.crypto.NoiseHandshake
import com.revik.wdt.crypto.ResponderHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlin.test.assertFailsWith
import kotlin.test.assertIs
import kotlin.test.assertNotNull
import kotlin.test.assertNull

internal val okPreamble = byteArrayOf(0x57, 0x44, 0x54, 0x32, 1, 0, 0, 0)
internal val controlPayload = """{"connectionPurpose":"control"}""".encodeToByteArray()
internal val deviceKeyPair = StaticKeyPair.generate()
internal val peerKeyPair = StaticKeyPair.generate()

internal val exchangeScope = CoroutineScope(SupervisorJob())

internal class ManualClock : MonotonicClock {
    private val now = MutableStateFlow(0L)
    private val wakingTime = MutableStateFlow(0L)

    var onRead: () -> Unit = {}

    override fun milliseconds(): Long {
        onRead()
        return now.value
    }

    override suspend fun awaitMilliseconds(instant: Long) {
        wakingTime.first { time -> time >= instant }
    }

    fun advanceTo(instant: Long) {
        now.value = instant
        wakingTime.value = instant
    }

    fun moveWithoutWaking(instant: Long) {
        now.value = instant
    }
}

internal class Rig(
    val isDeviceResponder: Boolean,
    capacityBytes: Int = Int.MAX_VALUE,
    blockingDispatcher: CoroutineDispatcher = Dispatchers.IO,
) {
    val clock = ManualClock()
    private val connections = InMemoryConnection.pair(capacityBytes)
    val device = connections.first
    val peer = connections.second
    val attempt = attemptOver(device, clock, blockingDispatcher)

    fun initiator(
        connectionIntent: ConnectionIntent = ConnectionIntent.Control(null),
        trustPoint: InitiatorTrustPoint = InitiatorTrustPoint { remoteFingerprint -> null },
    ): ConnectionInitiator =
        ConnectionInitiator
            .builder()
            .attempt(attempt)
            .staticKeyPair(deviceKeyPair)
            .connectionIntent(connectionIntent)
            .trustPoint(trustPoint)
            .build()

    fun responder(
        isServing: Boolean = true,
        trustPoint: ResponderTrustPoint = ResponderTrustPoint { remoteFingerprint, connectionIntent -> null },
    ): ConnectionResponder =
        ConnectionResponder
            .builder()
            .attempt(attempt)
            .staticKeyPair(deviceKeyPair)
            .trustPoint(trustPoint)
            .isServing(isServing)
            .build()

    suspend fun exchange(): CompletedExchange =
        if (isDeviceResponder) responder().exchange() else initiator().exchange()

    fun start(run: suspend () -> CompletedExchange = ::exchange): Deferred<Result<CompletedExchange>> =
        exchangeScope.async { runCatching { run() } }

    fun turns(payload: ByteArray = controlPayload): List<() -> ByteArray> =
        if (isDeviceResponder) initiatorTurns(payload) else responderTurns()

    fun deliver(turns: List<() -> ByteArray>) = turns.forEach { turn -> peer.write(turn()) }

    fun readFromDevice(length: Int): ByteArray = FrameReader(peer) {}.readExactly(length)

    fun readMessageFromDevice(message: HandshakeMessage): ByteArray =
        FrameReader(peer) {}.readFrame(message.lengthBytes, SessionFailure.PeerClosed)

    private fun initiatorTurns(payload: ByteArray): List<() -> ByteArray> {
        val handshake = InitiatorHandshake.start(peerKeyPair, HandshakePrologue.compose(okPreamble, okPreamble))
        return listOf(
            { okPreamble },
            {
                readFromDevice(okPreamble.size)
                framed(handshake.writeFirstMessage())
            },
            {
                handshake.readSecondMessage(readMessageFromDevice(HandshakeMessage.SECOND))
                framed(handshake.writeThirdMessage(payload))
            },
        )
    }

    private fun responderTurns(): List<() -> ByteArray> {
        val handshake = ResponderHandshake.start(peerKeyPair, HandshakePrologue.compose(okPreamble, okPreamble))
        return listOf(
            {
                readFromDevice(okPreamble.size)
                okPreamble
            },
            {
                handshake.readFirstMessage(readMessageFromDevice(HandshakeMessage.FIRST))
                framed(handshake.writeSecondMessage())
            },
        )
    }
}

internal fun attemptOver(
    connection: InMemoryConnection,
    clock: MonotonicClock,
    blockingDispatcher: CoroutineDispatcher = Dispatchers.IO,
    watchdogDispatcher: NeverBlockedDispatcher = NeverBlockedDispatcher(Dispatchers.Unconfined),
): HandshakeAttempt =
    HandshakeAttempt
        .builder()
        .connection(connection)
        .clock(clock)
        .blockingDispatcher(blockingDispatcher)
        .watchdogDispatcher(watchdogDispatcher)
        .connectionEstablishedAtMilliseconds(clock.milliseconds())
        .build()

internal fun assertNothingLeft(attempt: HandshakeAttempt) {
    attempt.ownedResources.forEach { resource ->
        when (resource) {
            is NoiseHandshake -> assertNull(resource.remoteStaticPublicKey())
            is HandshakeResult -> assertFailsWith<CryptoException> { resource.transportKeys.takeCiphers() }
        }
    }
}

internal fun forEachWait(check: (Boolean, Int) -> Unit) {
    listOf(false to 2, true to 3).forEach { (isDeviceResponder, waitCount) ->
        repeat(waitCount) { delivered -> check(isDeviceResponder, delivered) }
    }
}

internal fun <R> Deferred<R>.outcome(): R = runBlocking { withTimeout(GUARD_SECONDS * 1_000) { await() } }

internal fun Deferred<Result<CompletedExchange>>.completed(): CompletedExchange =
    assertNotNull(outcome().getOrNull(), outcome().exceptionOrNull()?.toString())

internal fun Deferred<Result<CompletedExchange>>.failure(): SessionFailure =
    assertIs<SessionException>(outcome().exceptionOrNull()).failure
