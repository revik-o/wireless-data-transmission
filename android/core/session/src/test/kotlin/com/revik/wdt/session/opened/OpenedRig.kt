package com.revik.wdt.session.opened

import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.EstablishedHandshake
import com.revik.wdt.session.handshake.GUARD_SECONDS
import com.revik.wdt.session.handshake.NeverBlockedDispatcher
import com.revik.wdt.session.handshake.Rig
import com.revik.wdt.session.handshake.assertClosed
import com.revik.wdt.session.handshake.completed
import com.revik.wdt.session.handshake.exchangeScope
import com.revik.wdt.session.handshake.peerKeyPair
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlin.test.assertEquals
import kotlin.test.assertNull

internal class TestDispatchers(
    val computing: CoroutineDispatcher = Dispatchers.Default,
    val blockingWork: CoroutineDispatcher = Dispatchers.IO,
    val immediate: CoroutineDispatcher = Dispatchers.Unconfined,
)

internal val dispatchers = TestDispatchers()

internal class OpenedRig(
    standing: PeerStanding = PeerStanding.TRUSTED_BY_PAIRING,
    capacityBytes: Int = Int.MAX_VALUE,
    isDeviceResponder: Boolean = true,
    scope: CoroutineScope = exchangeScope,
    configure: (OpenSession.Builder) -> Unit = {},
) {
    private val rig = Rig(isDeviceResponder, capacityBytes)
    val clock = rig.clock
    val device = rig.device
    val peer = rig.peer
    private val blocking = SuspensionCountingDispatcher()
    val handshake: EstablishedHandshake
    val session: OpenSession

    init {
        rig.trustView.standings[peerKeyPair.fingerprint] = standing
        val outcome = rig.start()
        rig.deliver(rig.wholeTurns())
        rig.readRecordFromDevice()
        handshake = outcome.completed()
        val builder =
            OpenSession
                .builder()
                .handshake(handshake)
                .clock(clock)
                .blockingDispatcher(blocking)
                .watchdogDispatcher(NeverBlockedDispatcher(dispatchers.immediate))
        configure(builder)
        session = builder.open(scope)
    }

    fun frameOf(record: Record): ByteArray = frameOfPlaintext(RecordCodec.encode(record))

    fun frameOfPlaintext(plaintext: ByteArray): ByteArray = rig.firstRecordTurn(plaintext)()

    fun peerSends(vararg records: Record) = records.forEach { record -> peer.write(frameOf(record)) }

    fun peerSendsNumbered(vararg numbers: Int) = numbers.forEach { number -> peerSends(numbered(number)) }

    fun peerReads(): Record = rig.readAnyRecordFromDevice()

    fun peerReadsNumber(): Int = numberOf(peerReads())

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

internal fun numbered(number: Int): Record =
    Record.ControlMessage(number.toString().padStart(5, '0').encodeToByteArray())

internal fun numberOf(record: Record): Int = (record as Record.ControlMessage).body.decodeToString().toInt()

internal fun textsOf(inbound: List<SessionInbound>): List<String> =
    inbound.map { item ->
        when (item) {
            is SessionInbound.Received -> numberOf(item.record).toString()
            is SessionInbound.Ended -> item.reason.toString()
        }
    }

internal fun <R> guarded(block: suspend CoroutineScope.() -> R): R =
    runBlocking { withTimeout(GUARD_SECONDS * 1_000 / 2) { block() } }
