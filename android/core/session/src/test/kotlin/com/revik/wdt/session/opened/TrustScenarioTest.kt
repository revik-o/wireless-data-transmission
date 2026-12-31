package com.revik.wdt.session.opened

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.ScenarioVectorCase
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.peerKeyPair
import com.revik.wdt.session.trust.PeerStanding
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.fail

class TrustScenarioTest : PipeGuardedTest() {
    private val playedWhole = listOf(0, 1, 3, 4, 6, 9, 12, 15, 35, 36, 40, 41, 42)
    private val playedWithoutTheClosingRecord = listOf(25, 28, 30, 31, 32, 33)
    private val casesThatDeliverTheFirstOffer = listOf(40, 41, 42)
    private val knownSteps = setOf("peer", "local", "expect")
    private val knownExpectations =
        setOf("peer", "withinMilliseconds", "pong", "error", "sessionClosed", "noMessage")

    @Test
    fun `plays the trust scenarios that the open session decides and counts those that wait`() {
        val cases = ScenarioVectorCase.load("scenarios/trust.json").cases
        val played = playedWhole + playedWithoutTheClosingRecord

        played.forEach { index -> play(index, cases[index]) }

        assertEquals(19 to 41, played.size to cases.size - played.size)
    }

    private fun play(
        index: Int,
        case: ScenarioVectorCase,
    ) {
        val connection = case.steps.firstNotNullOf { step -> step.optionalObject("peer") }
        val opened = opened(case.setup, intentOf(connection))
        val collected = opened.collecting()
        val expectations = case.steps.mapNotNull { step -> step.optionalObject("expect") }
        val codes = expectations.mapNotNull { expected -> expected.optionalObject("error") }.map(::codeOf)
        val closings = expectations.mapNotNull { expected -> expected.optionalObject("sessionClosed") }
        val isClosing = closings.isNotEmpty()
        closings.forEach { closing -> assertEquals(false, closing.requireBoolean("byPeer"), case.name) }
        opened.playSteps(case, isClosing)
        val refusal = codes.firstOrNull()?.let(SessionFailure::RefusedLocally)
        val closingReason = refusal ?: SessionFailure.BindingDeadlineMissed
        val ending = if (isClosing) closingReason else SessionFailure.PeerClosed
        if (!isClosing) {
            opened.assertNothingSent(case.name)
            opened.peer.endOutput()
        }
        opened.assertReleased()
        val delivered = if (index in casesThatDeliverTheFirstOffer) listOf("transferOffer") else emptyList()
        assertEquals(delivered + ending.toString(), textsOf(guarded { collected.await() }), case.name)
        assertEquals(0, opened.peer.unreadCount, case.name)
    }

    private fun OpenedRig.playSteps(
        case: ScenarioVectorCase,
        isClosing: Boolean,
    ) = case.steps.forEach { step ->
        assertEquals(emptySet(), step.memberNames - knownSteps, case.name)
        step.optionalObject("local")?.let { local -> advance(local) }
        step.optionalObject("peer")?.let { action -> perform(action) }
        val expected = step.optionalObject("expect") ?: return@forEach
        assertEquals(emptySet(), expected.memberNames - knownExpectations, case.name)
        if ("pong" in expected.memberNames) assertEquals(Record.Pong, peerReads(), case.name)
        if ("noMessage" in expected.memberNames) assertNothingSent(case.name)
        val error = expected.optionalObject("error")?.takeIf { code -> !isClosing }
        if (error != null) assertEquals(codeOf(error), peerReadsError().code, case.name)
    }

    private fun OpenedRig.assertNothingSent(name: String) {
        peerSends(Record.Ping)
        assertEquals(Record.Pong, peerReads(), name)
    }

    private fun OpenedRig.advance(local: JsonObject) {
        assertEquals("advanceTestClock", local.requireString("action"))
        clock.advanceTo(clock.milliseconds() + local.requireInteger("milliseconds"))
    }

    private fun OpenedRig.perform(action: JsonObject) =
        when (action.requireString("action")) {
            "ping" -> peerSends(Record.Ping)
            "send" -> peerSendsJson(action.requireString("json"))
            "connect" -> Unit
            else -> fail("unknown action of the peer")
        }

    private fun codeOf(error: JsonObject) =
        ErrorCode.entries.single { code -> code.wireName == error.requireString("code") }

    private fun intentOf(connection: JsonObject): ConnectionIntent =
        when (connection.requireString("connectionPurpose")) {
            "presence" -> {
                ConnectionIntent.Presence
            }

            "transferData" -> {
                val identifier =
                    requireNotNull(TransferIdentifier.parse(connection.requireString("transferIdentifier")))
                ConnectionIntent.TransferData(identifier, connection.requireInteger("streamIndex").toInt())
            }

            else -> {
                ConnectionIntent.Control(null)
            }
        }

    private fun opened(
        setup: JsonObject,
        intent: ConnectionIntent,
    ): OpenedRig {
        val source = setup.requireObjects("trustStore").singleOrNull()?.requireString("source")
        val standing =
            when (source) {
                "pairing" -> PeerStanding.TRUSTED_BY_PAIRING
                null -> PeerStanding.UNKNOWN
                else -> PeerStanding.TRUSTED_FROM_OFFER
            }
        val visibility = setup.requireString("visibility")
        return arranged(standing, intent) { view ->
            view.visibility = DeviceVisibility.entries.single { entry -> entry.wireName == visibility }
            view.isPairingScreenOpen = setup.requireBoolean("pairingScreenOpen")
            view.acceptedTransfers[peerKeyPair.fingerprint] =
                setup
                    .requireObjects("transfers")
                    .map { transfer -> transfer.requireString("transferIdentifier") }
                    .mapNotNull(TransferIdentifier::parse)
                    .toSet()
        }
    }
}
