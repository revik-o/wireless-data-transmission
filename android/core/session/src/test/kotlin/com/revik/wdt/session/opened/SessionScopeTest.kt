package com.revik.wdt.session.opened

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.ControlMessageType
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.peerKeyPair
import com.revik.wdt.session.trust.PeerStanding
import kotlin.test.Test
import kotlin.test.assertEquals

class SessionScopeTest : PipeGuardedTest() {
    private val untrusted = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)
    private val offer = sample(ControlMessageType.TRANSFER_OFFER)
    private val chunkEnd =
        validRecordOfType("03").let { bytes -> RecordCodec.decode(bytes, 0, bytes.size) as Record.ChunkRecord }

    @Test
    fun `an error before the first message does not lift the restriction of a named session`() {
        namedOnlyRig().assertEndsAt(numbered(1), sample(ControlMessageType.TRANSFER_PAUSE))
    }

    @Test
    fun `an accepted transfer may be cancelled or resumed, and then continued`() {
        val pause = sample(ControlMessageType.TRANSFER_PAUSE)

        namedOnlyRig().assertTreats(cancelOf() to null, pause to null)
    }

    @Test
    fun `the accepted transfer is asked for again at the first message`() {
        val opened = namedOnlyRig()

        opened.trustView.acceptedTransfers.remove(peerKeyPair.fingerprint)

        opened.assertEndsAt(cancelOf())
    }

    @Test
    fun `a session admitted by a pairing token is for pairing only, also when everyone may see the device`() {
        tokenRig().assertEndsAt(offer)
        tokenRig().assertEndsAt(cancelOf())
        tokenRig().assertEndsAt(sample(ControlMessageType.CLIPBOARD_FILES_REQUEST))
    }

    @Test
    fun `a session that is only for pairing sends nothing else`() {
        listOf(tokenRig(), OpenedRig(isDeviceResponder = false)).forEach { opened ->
            assertEquals(SendOutcome.REFUSED, guarded { opened.session.send(offer) })
            assertEquals(SendOutcome.REFUSED, guarded { opened.session.send(chunkEnd) })
            assertEquals(SendOutcome.QUEUED, opened.send(1))
            assertEquals(
                SendOutcome.QUEUED,
                guarded { opened.session.send(sample(ControlMessageType.PAIRING_REQUEST)) },
            )
            assertEquals(1, opened.peerReadsNumber())
            opened.session.close()
        }
    }

    @Test
    fun `a file request of a stranger ends its session, also when everyone may see the device`() {
        val request = sample(ControlMessageType.CLIPBOARD_FILES_REQUEST)

        OpenedRig(PeerStanding.UNKNOWN).assertEndsAt(request)
        OpenedRig(PeerStanding.UNKNOWN).assertEndsAt(numbered(1), request)
        OpenedRig(PeerStanding.UNKNOWN).assertTreats(offer to null, request to ErrorCode.UNEXPECTED_MESSAGE)
        OpenedRig(PeerStanding.TRUSTED_FROM_OFFER).assertTreats(request to null)
    }

    @Test
    fun `an answered pairing request does not let an offer in while the pairing screen admits the peer`() {
        pairingScreenRig().assertEndsAfterAnswering(sample(ControlMessageType.PAIRING_REQUEST), offer)
    }

    @Test
    fun `an answered message does not let a file request of a stranger in`() {
        val pause = sample(ControlMessageType.TRANSFER_PAUSE)

        OpenedRig(PeerStanding.UNKNOWN)
            .assertEndsAfterAnswering(pause, sample(ControlMessageType.CLIPBOARD_FILES_REQUEST))
    }

    @Test
    fun `a message that does not fit the use of the session is refused and not sent`() {
        val pause = sample(ControlMessageType.TRANSFER_PAUSE)
        val request = sample(ControlMessageType.CLIPBOARD_FILES_REQUEST)
        val otherOffer =
            messageFrom(ControlMessageEncoder.encode(offer).decodeToString().replace(TRANSFER, OTHER_TRANSFER))
        val (queued, refused) = SendOutcome.QUEUED to SendOutcome.REFUSED

        val offering = initiatorRig()
        assertEquals(
            listOf(queued, refused, refused, refused, queued),
            offering.outcomesOf(offer, otherOffer, cancelOf(OTHER_TRANSFER), request, pause),
        )
        assertEquals(queued, offering.send(1))
        assertEquals(listOf("transferOffer", "transferPause"), (1..2).map { turn -> offering.peerReadsType() })
        assertEquals(1, offering.peerReadsNumber())
        assertEquals(
            listOf(queued, refused, queued, queued),
            initiatorRig().outcomesOf(request, offer, request, cancelOf()),
        )
        assertEquals(
            listOf(queued, queued, queued),
            initiatorRig(ConnectionIntent.Presence).outcomesOf(cancelOf(), request, cancelOf(OTHER_TRANSFER)),
        )
        val answering = OpenedRig()
        assertEquals(listOf(refused), answering.outcomesOf(pause))
        answering.peerSends(offer)
        answering.awaitReaderWaiting()
        assertEquals(listOf(queued, refused, refused), answering.outcomesOf(pause, cancelOf(OTHER_TRANSFER), offer))
    }

    @Test
    fun `a file request of the side that did not open a control session leaves the use to the peer`() {
        val opened = OpenedRig()

        val outcomes = opened.outcomesOf(sample(ControlMessageType.CLIPBOARD_FILES_REQUEST))
        opened.peerSends(offer)
        opened.peer.endOutput()

        assertEquals(listOf(SendOutcome.REFUSED), outcomes)
        assertEquals(listOf("transferOffer", SessionFailure.PeerClosed.toString()), opened.received())
        assertEquals(0, opened.peer.unreadCount)
    }

    @Test
    fun `each role, purpose and use sends its own transfer messages and file requests and no other`() {
        val request = sample(ControlMessageType.CLIPBOARD_FILES_REQUEST)
        val opening = "transferOffer entryRestart transferResumeRequest transferCancel clipboardFilesRequest"
        val aboutFiles = "clipboardFilesRequest transferCancel"
        val presence = ConnectionIntent.Presence
        val dataStream = ConnectionIntent.TransferData(transferIdentifier, 1)

        assertSends(initiatorRig(), opening)
        assertSends(initiatorRig(), "$FROM_SENDER $FROM_EITHER") { guard -> guard.takesIntoUse(cancelOf()) }
        assertSends(initiatorRig(), aboutFiles) { guard -> guard.takesIntoUse(request) }
        assertSends(OpenedRig(), "")
        assertSends(OpenedRig(), "$FROM_RECEIVER $FROM_EITHER") { guard -> guard.judge(cancelOf()) }
        assertSends(OpenedRig(), "transferCancel") { guard -> guard.judge(request) }
        assertSends(initiatorRig(presence), aboutFiles)
        assertSends(arranged(PeerStanding.TRUSTED_BY_PAIRING, presence), aboutFiles)
        assertSends(initiatorRig(dataStream), "")
        assertSends(acceptedRig(dataStream), "chunkAcknowledgementBatch chunkRejection")
    }

    private fun assertSends(
        rig: OpenedRig,
        sent: String,
        use: (SessionGuard) -> Unit = {},
    ) {
        val judged = "$FROM_SENDER $FROM_RECEIVER $FROM_EITHER clipboardFilesRequest".split(" ")
        ControlMessageType.entries.forEach { type ->
            val guard = SessionGuard(rig.handshake).apply(use)
            val isSent = type.wireName !in judged || type.wireName in sent.split(" ")
            assertEquals(isSent, guard.takesIntoUse(sample(type)), type.wireName)
        }
        rig.session.close()
    }

    private fun OpenedRig.outcomesOf(vararg messages: ControlMessage): List<SendOutcome> =
        messages.map { message -> guarded { session.send(message) } }

    private fun OpenedRig.peerReadsType(): String = messageOf(peerReads()).type.wireName

    private fun OpenedRig.assertEndsAfterAnswering(
        answered: ControlMessage,
        refused: ControlMessage,
    ) {
        peerSends(answered)
        assertEquals(ErrorCode.UNEXPECTED_MESSAGE, peerReadsError().code)
        peerSends(refused)
        assertReleased()
        assertEquals(listOf(untrusted.toString()), received())
    }

    private fun OpenedRig.assertEndsAt(vararg messages: ControlMessage) {
        val collected = collecting()
        peerSends(*messages)
        assertReleased()
        val delivered = messages.dropLast(1).map { message -> numberOf(message).toString() }
        assertEquals(delivered + untrusted.toString(), textsOf(guarded { collected.await() }))
    }
}
