package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoException
import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.InitiatorHandshake
import com.revik.wdt.crypto.NoiseHandshake
import com.revik.wdt.crypto.ResponderHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.crypto.TransportCiphers
import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.device.DeviceDescription
import com.revik.wdt.protocol.device.DeviceKind
import com.revik.wdt.protocol.device.Platform
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.message.ReceivedControlMessage
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.FrameReader
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.framed
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.FakeTrustView
import com.revik.wdt.session.trust.TrustObservation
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
import java.util.concurrent.atomic.AtomicInteger
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertIs
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.fail

internal val okPreamble = byteArrayOf(0x57, 0x44, 0x54, 0x32, 1, 0, 0, 0)
internal val controlPayload = """{"connectionPurpose":"control"}""".encodeToByteArray()
internal val deviceKeyPair = StaticKeyPair.generate()
internal val peerKeyPair = StaticKeyPair.generate()
internal val localHello = helloOf("Device")
internal val peerHello = helloOf("Peer")

internal val exchangeScope = CoroutineScope(SupervisorJob())

internal class ManualClock : MonotonicClock {
    private val now = MutableStateFlow(0L)
    private val wakingTime = MutableStateFlow(0L)
    private val returnsWithoutWaiting = AtomicInteger()

    var onRead: () -> Unit = {}

    override fun milliseconds(): Long {
        onRead()
        return now.value
    }

    override suspend fun awaitMilliseconds(instant: Long) {
        if (wakingTime.value >= instant) {
            check(returnsWithoutWaiting.incrementAndGet() < 1_000) { "The waiter spins on the instant $instant" }
        }
        wakingTime.first { time -> time >= instant }
    }

    fun advanceTo(instant: Long) {
        returnsWithoutWaiting.set(0)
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
    val blockingDispatcher: CoroutineDispatcher = Dispatchers.IO,
) {
    val clock = ManualClock()
    private val connections = InMemoryConnection.pair(capacityBytes)
    val device = connections.first
    val peer = connections.second
    val attempt = attemptOver(device, clock, blockingDispatcher)
    val trustView = FakeTrustView(deviceKeyPair)
    private var peerHandshake: NoiseHandshake? = null
    private val peerCiphers: TransportCiphers by lazy {
        val handshake = assertNotNull(peerHandshake)
        if (handshake is ResponderHandshake) {
            handshake.readThirdMessage(readMessageFromDevice(HandshakeMessage.THIRD))
        }
        handshake.split().transportKeys.takeCiphers()
    }

    fun initiator(
        connectionIntent: ConnectionIntent = ConnectionIntent.Control(null),
        observation: TrustObservation = observing(ExpectedPeer.Unverified),
    ): ConnectionInitiator =
        ConnectionInitiator
            .builder()
            .attempt(attempt)
            .connectionIntent(connectionIntent)
            .trustObservation(observation)
            .localDeviceHello(localHello)
            .build()

    fun observing(expectedPeer: ExpectedPeer) = TrustObservation.startingNow(trustView, expectedPeer)

    fun responder(isServing: Boolean = true): ConnectionResponder =
        ConnectionResponder
            .builder()
            .attempt(attempt)
            .trustView(trustView)
            .localDeviceHello(localHello)
            .isServing(isServing)
            .build()

    suspend fun exchange(): EstablishedHandshake =
        if (isDeviceResponder) responder().exchange() else initiator().exchange()

    fun start(run: suspend () -> EstablishedHandshake = ::exchange): Deferred<Result<EstablishedHandshake>> =
        exchangeScope.async { runCatching { run() } }

    fun turns(
        payload: ByteArray = controlPayload,
        keyPair: StaticKeyPair = peerKeyPair,
    ): List<() -> ByteArray> = if (isDeviceResponder) initiatorTurns(payload, keyPair) else responderTurns(keyPair)

    fun wholeTurns(
        payload: ByteArray = controlPayload,
        keyPair: StaticKeyPair = peerKeyPair,
    ): List<() -> ByteArray> = turns(payload, keyPair) + firstRecordTurn()

    fun firstRecordTurn(record: ByteArray = recordOf(peerHello)): () -> ByteArray =
        { peerCiphers.sendingCipher.encryptFrame(record) }

    fun deliver(turns: List<() -> ByteArray>) = turns.forEach { turn -> peer.write(turn()) }

    fun readFromDevice(length: Int): ByteArray = FrameReader(peer) {}.readExactly(length)

    fun readMessageFromDevice(message: HandshakeMessage): ByteArray =
        FrameReader(peer) {}.readFrame(message.lengthBytes, SessionFailure.PeerClosed)

    fun readRecordFromDevice(): ControlMessage {
        val record = assertIs<Record.ControlMessage>(readAnyRecordFromDevice())
        return assertIs<ReceivedControlMessage.Valid>(ControlMessageDecoder.decode(record.body)).message
    }

    fun readAnyRecordFromDevice(): Record {
        val allowed = ProtocolLimits.MINIMUM_TRANSPORT_FRAME_BYTES..ProtocolLimits.MAXIMUM_TRANSPORT_FRAME_BYTES
        val cipher = peerCiphers.receivingCipher
        val frame = FrameReader(peer) {}.readFrame(allowed, SessionFailure.PeerClosed)
        val length = cipher.decryptInPlace(frame, 0, frame.size)
        return RecordCodec.decode(frame, 0, length)
    }

    fun readErrorFromDevice(): ErrorCode = assertIs<ErrorMessage>(readRecordFromDevice()).code

    private fun initiatorTurns(
        payload: ByteArray,
        keyPair: StaticKeyPair,
    ): List<() -> ByteArray> {
        val handshake = InitiatorHandshake.start(keyPair, HandshakePrologue.compose(okPreamble, okPreamble))
        peerHandshake = handshake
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

    private fun responderTurns(keyPair: StaticKeyPair): List<() -> ByteArray> {
        val handshake = ResponderHandshake.start(keyPair, HandshakePrologue.compose(okPreamble, okPreamble))
        peerHandshake = handshake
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

internal fun helloOf(
    deviceName: String,
    protocolVersion: Int = 1,
): DeviceHello =
    DeviceHello
        .builder()
        .device(
            DeviceDescription
                .builder()
                .deviceName(deviceName)
                .deviceKind(DeviceKind.LAPTOP)
                .platform(Platform.LINUX)
                .operatingSystemVersion("13")
                .applicationVersion("2.0.0")
                .capabilities(emptySet())
                .build(),
        ).protocolVersion(protocolVersion)
        .maximumParallelStreams(1)
        .build()

internal fun recordOf(message: ControlMessage): ByteArray =
    RecordCodec.encode(Record.ControlMessage(ControlMessageEncoder.encode(message)))

internal suspend fun ConnectionInitiator.exchange(): EstablishedHandshake =
    handedOver { takeOver -> exchange(takeOver) }

internal suspend fun ConnectionResponder.exchange(): EstablishedHandshake =
    handedOver { takeOver -> exchange(takeOver) }

private suspend fun handedOver(run: suspend ((EstablishedHandshake) -> Unit) -> Unit): EstablishedHandshake {
    var established: EstablishedHandshake? = null
    run { result -> established = result }
    return assertNotNull(established)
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
            is HandshakeResult -> assertClosed(resource)
            is TransportCiphers -> assertClosed(resource)
            is StaticKeyPair -> assertWiped(resource)
            else -> fail("an owned ${resource.javaClass.simpleName} is not checked")
        }
    }
}

private fun assertClosed(result: HandshakeResult) {
    assertFailsWith<CryptoException> { result.transportKeys.takeCiphers() }
    assertFailsWith<CryptoException> { result.startSasExchange() }
}

internal fun assertWiped(keyPair: StaticKeyPair) {
    val refused = assertFailsWith<CryptoException> { keyPair.copy() }
    assertEquals(CryptoFailure.KEY_PAIR_CLOSED, refused.failure)
}

internal fun assertClosed(ciphers: TransportCiphers) {
    val sent = assertFailsWith<CryptoException> { ciphers.sendingCipher.encryptFrame(okPreamble) }
    val received = assertFailsWith<CryptoException> { ciphers.receivingCipher.decryptInPlace(ByteArray(17), 0, 17) }
    assertEquals(listOf(CryptoFailure.CLOSED, CryptoFailure.CLOSED), listOf(sent.failure, received.failure))
}

internal fun forEachWait(check: (Boolean, Int) -> Unit) {
    listOf(false to 2, true to 3).forEach { (isDeviceResponder, waitCount) ->
        repeat(waitCount) { delivered -> check(isDeviceResponder, delivered) }
    }
}

internal fun <R> Deferred<R>.outcome(): R = runBlocking { withTimeout(GUARD_SECONDS * 1_000) { await() } }

internal fun Deferred<Result<EstablishedHandshake>>.completed(): EstablishedHandshake =
    assertNotNull(outcome().getOrNull(), outcome().exceptionOrNull()?.toString())

internal fun Deferred<Result<EstablishedHandshake>>.failure(): SessionFailure =
    assertIs<SessionException>(outcome().exceptionOrNull()).failure
