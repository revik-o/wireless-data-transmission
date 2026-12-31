package com.revik.wdt.session.opened

import com.revik.wdt.conformance.vectors.MessageVectorCase
import com.revik.wdt.conformance.vectors.RecordVectorCase
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.ControlMessageType
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.NeverBlockedDispatcher
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.peerKeyPair
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.FakeTrustView
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.asCoroutineDispatcher
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import kotlin.test.Test
import kotlin.test.assertEquals

internal val transferIdentifier = requireNotNull(TransferIdentifier.parse(TRANSFER))
internal val pairingToken = requireNotNull(PairingToken.parse("A".repeat(26)))

internal const val FROM_SENDER =
    "transferOffer manifestBatch entryEndBatch entryRestart entryUnavailable transferResumeRequest"
internal const val FROM_RECEIVER =
    "transferDecision chunkAcknowledgementBatch chunkRejection entryCompletionBatch entryRestartRequest " +
        "resumeState transferCompleted"
internal const val FROM_EITHER = "transferPause transferContinue transferCancel"

internal fun sample(type: ControlMessageType): ControlMessage =
    messageFrom(
        MessageVectorCase
            .load("messages/${type.wireName}.json")
            .cases
            .first { case -> case.expected == "valid" }
            .fields
            .requireString("json"),
    )

internal fun validRecordOfType(type: String): ByteArray =
    RecordVectorCase
        .load("records/records.json")
        .cases
        .filter { case -> case.expected == "valid" }
        .map { case -> case.fields.optionalString("recordHex").orEmpty() }
        .first { hex -> hex.startsWith(type) }
        .hexToByteArray()

internal fun initiatorRig(
    intent: ConnectionIntent = ConnectionIntent.Control(null),
    standing: PeerStanding = PeerStanding.TRUSTED_BY_PAIRING,
    capacityBytes: Int = Int.MAX_VALUE,
) = OpenedRig(
    standing,
    capacityBytes = capacityBytes,
    isDeviceResponder = false,
    arrangement = RigArrangement(intent, ExpectedPeer.Fingerprint(peerKeyPair.fingerprint)),
)

internal fun arranged(
    standing: PeerStanding,
    intent: ConnectionIntent = ConnectionIntent.Control(null),
    arrange: (FakeTrustView) -> Unit = {},
) = OpenedRig(standing, arrangement = RigArrangement(intent, arrange = arrange))

internal fun acceptedRig(intent: ConnectionIntent) =
    arranged(PeerStanding.TRUSTED_BY_PAIRING, intent) { view ->
        view.acceptedTransfers[peerKeyPair.fingerprint] = setOf(transferIdentifier)
    }

internal fun namedOnlyRig() =
    arranged(PeerStanding.UNKNOWN) { view ->
        view.visibility = DeviceVisibility.TRUSTED_ONLY
        view.acceptedTransfers[peerKeyPair.fingerprint] = setOf(transferIdentifier)
    }

internal fun pairingScreenRig() =
    arranged(PeerStanding.UNKNOWN) { view ->
        view.visibility = DeviceVisibility.TRUSTED_ONLY
        view.isPairingScreenOpen = true
    }

internal fun tokenRig() =
    arranged(PeerStanding.UNKNOWN, ConnectionIntent.Control(pairingToken)) { view ->
        view.isPairingScreenOpen = true
        view.validPairingToken = pairingToken
    }

private fun encoded(message: ControlMessage) = ControlMessageEncoder.encode(message).decodeToString()

internal fun OpenedRig.assertTreats(vararg turns: Pair<ControlMessage, ErrorCode?>) {
    val collected = collecting()
    turns.forEach { (message, answer) ->
        peerSends(message)
        if (answer != null) assertEquals(answer, peerReadsError().code, encoded(message))
    }
    peer.endOutput()
    val delivered = guarded { collected.await() }.filterIsInstance<SessionInbound.Message>()
    val expected = turns.filter { turn -> turn.second == null }.map { turn -> encoded(turn.first) }
    assertEquals(expected, delivered.map { item -> encoded(item.message) })
    assertReleased()
}

class PlaceRulesTest : PipeGuardedTest() {
    private val refused = ErrorCode.UNEXPECTED_MESSAGE
    private val onPresence =
        "clipboardItem presenceStatus callStateChanged callCommand callCommandResult phoneAlertState " +
            "phoneAlertSubscription phoneMessage phoneAlertAcknowledgement capabilitiesUpdate " +
            "clipboardFilesRequest transferCancel"

    private val data = ConnectionIntent.TransferData(transferIdentifier, 1)

    @Test
    fun `each purpose and direction takes its own message types and no other`() {
        assertTakes(OpenedRig(), "$FROM_SENDER $FROM_EITHER", listOf(cancelOf()))
        assertTakes(boundInitiator(), "$FROM_RECEIVER $FROM_EITHER")
        assertTakes(arranged(PeerStanding.TRUSTED_BY_PAIRING, ConnectionIntent.Presence), onPresence)
        assertTakes(initiatorRig(ConnectionIntent.Presence), onPresence)
        assertTakes(acceptedRig(data), "")
        assertTakes(initiatorRig(data), "chunkAcknowledgementBatch chunkRejection")
    }

    @Test
    fun `the pairing request and the three code messages are unexpectedMessage, or untrustedPeer on a named session`() {
        val (request, codes) =
            "pairingRequest sasCommitment sasNonce sasReveal"
                .split(" ")
                .map { name -> sample(ControlMessageType.entries.single { type -> type.wireName == name }) }
                .let { messages -> messages.first() to messages.drop(1) }
        val unrestricted =
            listOf(
                OpenedRig(),
                OpenedRig(PeerStanding.UNKNOWN),
                arranged(PeerStanding.TRUSTED_BY_PAIRING, ConnectionIntent.Presence),
                acceptedRig(data),
                initiatorRig(),
                OpenedRig(isDeviceResponder = false),
            )
        val untrusted = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)

        unrestricted.forEach { rig ->
            rig.assertTreats(*(codes + request).map { message -> message to refused }.toTypedArray())
        }
        listOf(::tokenRig, ::pairingScreenRig).forEach { named ->
            named().assertTreats(request to refused)
            codes.forEach { code -> named().apply { peerSends(code) }.assertEnded(untrusted) }
        }
        namedOnlyRig().apply { peerSends(request) }.assertEnded(untrusted)
    }

    @Test
    fun `a session takes one transfer, or the requests for files and their answers`() {
        val offer = sample(ControlMessageType.TRANSFER_OFFER)
        val request = sample(ControlMessageType.CLIPBOARD_FILES_REQUEST)
        val pause = sample(ControlMessageType.TRANSFER_PAUSE)

        OpenedRig()
            .assertTreats(pause to refused, offer to null, cancelOf(OTHER_TRANSFER) to refused, request to refused)
        OpenedRig()
            .assertTreats(request to null, offer to refused, request to null, cancelOf(OTHER_TRANSFER) to null)
        listOf(ControlMessageType.ENTRY_RESTART, ControlMessageType.TRANSFER_RESUME_REQUEST).forEach { type ->
            OpenedRig().assertTreats(sample(type) to null, pause to null)
        }
        initiatorRig().assertTreats(sample(ControlMessageType.TRANSFER_DECISION) to refused, cancelOf() to refused)
        val requester = initiatorRig()
        guarded { requester.session.send(request) }
        requester.peerReads()
        requester.assertTreats(offer to refused, cancelOf(OTHER_TRANSFER) to null)
    }

    @Test
    fun `an error that names a transfer the session is not bound to is dropped without an answer`() {
        val opened = OpenedRig()
        val collected = opened.collecting()

        fun errorAbout(identifier: String) =
            messageFrom("""{"type":"error","code":"cancelled","transferIdentifier":"$identifier"}""")

        opened.peerSends(errorAbout(TRANSFER), numbered(1), cancelOf())
        opened.peerSends(errorAbout(OTHER_TRANSFER), errorAbout(TRANSFER))
        opened.peerSendsJson("""{"type":"error","transferIdentifier":"$OTHER_TRANSFER"}""")
        opened.peerSends(Record.Ping)
        assertEquals(Record.Pong, opened.peerReads())
        opened.peer.endOutput()

        val expected = listOf("1", "1", "cancelled", SessionFailure.PeerClosed.toString())
        assertEquals(expected, textsOf(guarded { collected.await() }))
    }

    @Test
    fun `a side that opened the session refuses every chunk record`() {
        listOf(boundInitiator() to "02", initiatorRig(data) to "03").forEach { (rig, type) ->
            rig.peer.write(rig.frameOfPlaintext(validRecordOfType(type)))

            rig.assertEnded(SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION))
        }
    }

    @Test
    fun `a waiting answer gets the five seconds after a writer failure, whichever side sees the failure first`() {
        listOf(false, true).forEach { isWatchdogLate ->
            val watchdog = Executors.newSingleThreadExecutor()
            val opened =
                OpenedRig(capacityBytes = 30) { builder ->
                    val late = NeverBlockedDispatcher(watchdog.asCoroutineDispatcher())
                    if (isWatchdogLate) builder.watchdogDispatcher(late)
                }
            opened.send(1)
            opened.awaitWriterStuck()
            (2..17).forEach { number -> opened.send(number) }
            opened.peerSends(sample(ControlMessageType.TRANSFER_PAUSE))
            opened.awaitDeliveryBlocked(stuckWriters = 1)
            val release = CountDownLatch(1)
            watchdog.execute { release.await() }

            opened.device.afterWrite = { throw writerFailure }
            opened.peerReads()
            opened.awaitReaderWaiting()
            release.countDown()
            repeat(3) { watchdog.submit {}.get() }
            opened.peerSendsNumbered(7)
            opened.awaitReaderWaiting()

            opened.assertOpen()
            opened.clock.advanceTo(5_000)
            opened.assertReleased()
            val expected = listOf("7", SessionFailure.ConnectionFailed(writerFailure).toString())
            assertEquals(expected, opened.received())
            watchdog.shutdown()
        }
    }

    @Test
    fun `a close, a removal and the binding deadline do not wait for the five seconds after a writer failure`() {
        val closed = OpenedRig().apply { failWriter() }
        closed.session.close()
        closed.assertEnded(SessionFailure.ClosedLocally)

        val removed = OpenedRig().apply { failWriter() }
        removed.trustView.revoke(peerKeyPair.fingerprint)
        removed.assertEnded(SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER))

        val stranger = OpenedRig(PeerStanding.UNKNOWN)
        stranger.clock.advanceTo(8_000)
        stranger.failWriter()
        stranger.clock.advanceTo(10_000)
        stranger.assertEnded(SessionFailure.BindingDeadlineMissed)
    }

    @Test
    fun `unsupported and malformed messages are answered, and only the bound transfer hears of its own`() {
        val opened = OpenedRig()
        opened.peerSends(cancelOf())
        val collected = opened.collecting()

        fun answerTo(body: String) = opened.apply { peerSendsJson(body) }.peerReadsError()

        fun malformedPause(identifier: String) =
            answerTo("""{"type":"transferPause","transferIdentifier":"$identifier"}""")

        assertEquals(ErrorCode.UNSUPPORTED_MESSAGE_TYPE, answerTo("""{"type":"hologram"}""").code)
        assertEquals(ErrorCode.MALFORMED_MESSAGE, answerTo("""{"type":"presenceStatus"}""").code)
        assertEquals(null, malformedPause(OTHER_TRANSFER).transferIdentifier)
        val about = malformedPause(TRANSFER)
        assertEquals(ErrorCode.MALFORMED_MESSAGE to transferIdentifier, about.code to about.transferIdentifier)
        opened.peerSendsJson("""{"type":"error"}""")
        opened.peer.endOutput()

        val expected = listOf("1", "malformed", "internalError", SessionFailure.PeerClosed.toString())
        assertEquals(expected, textsOf(guarded { collected.await() }))
    }

    @Test
    fun `an answer waits for room in a full queue and is dropped after the writer has failed`() {
        val pause = sample(ControlMessageType.TRANSFER_PAUSE)
        val stuck = OpenedRig(capacityBytes = 30)
        stuck.send(1)
        stuck.awaitWriterStuck()
        (2..17).forEach { number -> stuck.send(number) }
        stuck.peerSends(pause)
        stuck.awaitDeliveryBlocked(stuckWriters = 1)
        val written = (1..18).map { messageOf(stuck.peerReads()) }
        assertEquals(ErrorCode.UNEXPECTED_MESSAGE, (written.last() as ErrorMessage).code)
        stuck.session.close()

        val failed = OpenedRig()
        failed.failWriter()
        failed.peerSends(pause)
        failed.peerSendsNumbered(7)
        failed.peer.endOutput()
        assertEquals("7", failed.received().first())
    }

    @Test
    fun `a chunk record is taken once the control session is bound`() {
        val opened = OpenedRig()
        val chunk = validRecordOfType("02")

        opened.peerSends(cancelOf())
        opened.peer.write(opened.frameOfPlaintext(chunk))
        opened.peer.endOutput()

        assertEquals(listOf("1", "chunk", SessionFailure.PeerClosed.toString()), opened.received())
    }

    private fun boundInitiator(): OpenedRig {
        val rig = initiatorRig()
        guarded { rig.session.send(cancelOf()) }
        assertEquals(Record.ControlMessage::class, rig.peerReads()::class)
        return rig
    }

    private fun assertTakes(
        rig: OpenedRig,
        taken: String,
        before: List<ControlMessage> = emptyList(),
    ) {
        val names = taken.split(" ") + ControlMessageType.ERROR.wireName
        val turns =
            ControlMessageType.entries.map { type ->
                sample(type) to ErrorCode.UNEXPECTED_MESSAGE.takeIf { type.wireName !in names }
            }
        rig.assertTreats(*(before.map { message -> message to null } + turns).toTypedArray())
    }
}
