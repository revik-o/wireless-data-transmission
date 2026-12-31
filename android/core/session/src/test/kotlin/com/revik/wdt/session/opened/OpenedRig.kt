package com.revik.wdt.session.opened

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.message.ReceivedControlMessage
import com.revik.wdt.protocol.message.TransferCancel
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.EstablishedHandshake
import com.revik.wdt.session.handshake.GUARD_SECONDS
import com.revik.wdt.session.handshake.NeverBlockedDispatcher
import com.revik.wdt.session.handshake.Rig
import com.revik.wdt.session.handshake.assertClosed
import com.revik.wdt.session.handshake.completed
import com.revik.wdt.session.handshake.exchange
import com.revik.wdt.session.handshake.exchangeScope
import com.revik.wdt.session.handshake.peerKeyPair
import com.revik.wdt.session.handshake.recordOf
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.FakeTrustView
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlin.test.assertNull

private const val FLOOD_BACKLOG_BYTES = 4_096
private const val FLOOD_PONGS_READ = 100

internal class TestDispatchers(
    val computing: CoroutineDispatcher = Dispatchers.Default,
    val blockingWork: CoroutineDispatcher = Dispatchers.IO,
    val immediate: CoroutineDispatcher = Dispatchers.Unconfined,
)

internal val dispatchers = TestDispatchers()

internal class RigArrangement(
    val intent: ConnectionIntent = ConnectionIntent.Control(null),
    val expectedPeer: ExpectedPeer = ExpectedPeer.Unverified,
    val exchangedAtMilliseconds: Long = 0,
    val openedAtMilliseconds: Long = exchangedAtMilliseconds,
    val arrange: (FakeTrustView) -> Unit = {},
    val beforeOpening: (FakeTrustView) -> Unit = {},
)

internal class OpenedRig(
    standing: PeerStanding = PeerStanding.TRUSTED_BY_PAIRING,
    capacityBytes: Int = Int.MAX_VALUE,
    isDeviceResponder: Boolean = true,
    scope: CoroutineScope = exchangeScope,
    arrangement: RigArrangement = RigArrangement(),
    configure: (OpenSession.Builder) -> Unit = {},
) {
    private val rig = Rig(isDeviceResponder, capacityBytes)
    val clock = rig.clock
    val device = rig.device
    val peer = rig.peer
    val trustView = rig.trustView
    private val blocking = SuspensionCountingDispatcher()
    val handshake: EstablishedHandshake
    val session: OpenSession

    init {
        trustView.standings[peerKeyPair.fingerprint] = standing
        arrangement.arrange(trustView)
        val outcome =
            rig.start {
                if (isDeviceResponder) {
                    rig.responder().exchange()
                } else {
                    rig.initiator(arrangement.intent, rig.observing(arrangement.expectedPeer)).exchange()
                }
            }
        clock.moveWithoutWaking(arrangement.exchangedAtMilliseconds)
        rig.deliver(rig.wholeTurns(ConnectionIntentEncoder.encode(arrangement.intent)))
        rig.readRecordFromDevice()
        handshake = outcome.completed()
        clock.moveWithoutWaking(arrangement.openedAtMilliseconds)
        val builder =
            OpenSession
                .builder()
                .handshake(handshake)
                .blockingDispatcher(blocking)
                .watchdogDispatcher(NeverBlockedDispatcher(dispatchers.immediate))
        configure(builder)
        arrangement.beforeOpening(trustView)
        session = builder.open(scope)
    }

    fun frameOf(record: Record): ByteArray = frameOfPlaintext(RecordCodec.encode(record))

    fun frameOf(message: ControlMessage): ByteArray = frameOfPlaintext(recordOf(message))

    fun frameOfPlaintext(plaintext: ByteArray): ByteArray = rig.firstRecordTurn(plaintext)()

    fun peerSends(vararg records: Record) = records.forEach { record -> peer.write(frameOf(record)) }

    fun peerSendsNumbered(vararg numbers: Int) = peerSends(*numbers.map(::numbered).toTypedArray())

    fun peerSends(vararg messages: ControlMessage) = messages.forEach { message -> peer.write(frameOf(message)) }

    fun peerSendsJson(body: String) = peer.write(frameOfPlaintext(byteArrayOf(1) + body.encodeToByteArray()))

    fun peerReadsError(): ErrorMessage = assertIs<ErrorMessage>(messageOf(peerReads()))

    fun peerReads(): Record = rig.readAnyRecordFromDevice()

    fun peerReadsNumber(): Int = numberOf(messageOf(peerReads()))

    fun floodedWithPings(): Job {
        val flood =
            exchangeScope.launch(dispatchers.blockingWork) {
                while (device.ending == null) {
                    if (device.unreadCount < FLOOD_BACKLOG_BYTES) peerSends(Record.Ping) else Thread.yield()
                }
            }
        repeat(FLOOD_PONGS_READ) { peerReads() }
        return flood
    }

    fun awaitReaderWaiting() = peer.awaitOtherSideWaiting()

    fun awaitWriterStuck() = peer.awaitOtherSideBlockedWriting()

    fun awaitDeliveryBlocked(stuckWriters: Int = 0) = guarded { blocking.awaitRunning(stuckWriters) }

    fun awaitWriterIdle() {
        awaitReaderWaiting()
        guarded { blocking.awaitRunning(1) }
    }

    fun send(number: Int): SendOutcome = guarded { session.send(numbered(number)) }

    fun failWriter() {
        device.writeFailure = writerFailure
        guarded {
            do {
                val outcome = session.send(numbered(0))
            } while (outcome == SendOutcome.QUEUED)
        }
    }

    fun collecting(): Deferred<List<SessionInbound>> =
        exchangeScope.async(dispatchers.computing) { session.records().toList() }

    fun received(): List<String> = textsOf(guarded { session.records().toList() })

    fun assertOpen() = assertNull(device.ending?.let { received().last() }, "the session has ended")

    fun assertReleased() {
        guarded { session.awaitReleased() }
        assertEquals("aborted", device.ending)
        assertClosed(handshake.ciphers)
    }

    fun assertEnded(reason: SessionFailure) {
        assertReleased()
        assertEquals(reason.toString(), received().last())
    }
}

internal val writerFailure = java.io.IOException("broken")

internal const val TRANSFER = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"
internal const val OTHER_TRANSFER = "a3f5c1d2-7e8b-4a9c-8d0e-2f3a4b5c6d7e"

internal fun messageFrom(body: String): ControlMessage =
    assertIs<ReceivedControlMessage.Valid>(ControlMessageDecoder.decode(body.encodeToByteArray())).message

internal fun cancelOf(identifier: String = TRANSFER): ControlMessage =
    messageFrom("""{"type":"transferCancel","transferIdentifier":"$identifier","reason":"userRequested"}""")

internal fun numbered(number: Int): ControlMessage =
    ErrorMessage
        .builder()
        .code(ErrorCode.INTERNAL_ERROR)
        .detail(number.toString().padStart(5, '0'))
        .build()

internal fun messageOf(record: Record): ControlMessage =
    messageFrom((record as Record.ControlMessage).body.decodeToString())

internal fun numberOf(message: ControlMessage): Int = requireNotNull((message as ErrorMessage).detail).toInt()

internal fun textsOf(inbound: List<SessionInbound>): List<String> =
    inbound.map { item ->
        when (item) {
            is SessionInbound.Message -> textOf(item.message)
            is SessionInbound.Chunk -> "chunk"
            is SessionInbound.MalformedTransferMessage -> "malformed"
            is SessionInbound.Ended -> item.reason.toString()
        }
    }

private fun textOf(message: ControlMessage): String =
    when (message) {
        is ErrorMessage -> message.detail?.let { numberOf(message).toString() } ?: message.code.wireName
        is TransferCancel -> "1"
        else -> message.type.wireName
    }

internal fun <R> guarded(block: suspend CoroutineScope.() -> R): R =
    runBlocking { withTimeout(GUARD_SECONDS * 1_000 / 2) { block() } }
