package com.revik.wdt.session.handshake

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.ScenarioVectorCase
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.ExpectedPeer
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class OwnKeyScenarioTest : PipeGuardedTest() {
    private val cases = ScenarioVectorCase.load("scenarios/own-key.json").cases
    private val waiting = cases.filter { case -> case.steps.any { step -> step.peerAction() == "send" } }
    private val decided = cases - waiting.toSet()

    @Test
    fun `five cases are decided here and one waits for the pairing request`() {
        assertEquals(5 to 1, decided.size to waiting.size)
    }

    @Test
    fun `every decided case ends as the scenario says`() {
        decided.forEach { case ->
            if (case.steps.first().optionalObject("local") == null) playAsResponder(case) else playAsInitiator(case)
        }
    }

    @Test
    fun `the own key with the valid shown token is refused`() {
        playAsResponder(waiting.single())
    }

    private fun playAsResponder(case: ScenarioVectorCase) {
        val rig = rigOf(case, isDeviceResponder = true)
        val connect = case.steps[0].requireObject("peer")
        assertEquals("connect", connect.requireString("action"), case.name)
        val error = case.steps[1].requireObject("expect").requireObject("error")
        val closed = case.steps[2].requireObject("expect").requireObject("sessionClosed")
        val payload = ConnectionIntentEncoder.encode(intentOf(connect))
        val outcome = rig.start()
        rig.deliver(rig.turns(payload, peerKeyPairOf(case, connect.requireString("name"))))

        assertEquals(error.requireString("code"), rig.readErrorFromDevice().wireName, case.name)
        assertEquals(false, closed.requireBoolean("byPeer"), case.name)
        assertEquals(-1, rig.peer.read(ByteArray(1), 0, 1), case.name)
        rig.peer.endOutput()
        assertEquals(SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER), outcome.failure(), case.name)
        assertEquals("aborted", rig.device.ending, case.name)
    }

    private fun playAsInitiator(case: ScenarioVectorCase) {
        val rig = rigOf(case, isDeviceResponder = false)
        val pairing = case.steps[0].requireObject("local")
        val listen = case.steps[1].requireObject("peer")
        assertEquals("listen", listen.requireString("action"), case.name)
        val aborted = case.steps[2].requireObject("expect").requireObject("handshakeAborted")
        val failureState = case.steps[3].requireObject("expect").requireObject("localState")
        val expected = assertNotNull(DeviceFingerprint.parse(pairing.requireString("qrFingerprint")))
        val intent = ConnectionIntent.Control(PairingToken.parse(pairing.requireString("qrToken")))
        val initiator = rig.initiator(intent, rig.observing(ExpectedPeer.Fingerprint(expected)))
        val outcome = rig.start { initiator.exchange() }
        rig.deliver(rig.turns(keyPair = peerKeyPairOf(case, listen.requireString("name"))))

        val kind = failureState.requireObject("connectionFailure").requireString("failureKind")
        assertEquals(HandshakeFailureKind.REMOTE_KEY_MISMATCH.wireName, kind, case.name)
        val mismatch = SessionFailure.Handshake(HandshakeFailureKind.REMOTE_KEY_MISMATCH)
        assertEquals(mismatch, outcome.failure(), case.name)
        assertEquals(false, aborted.requireBoolean("messageThreeReceived"), case.name)
        assertEquals(0, rig.peer.unreadCount, case.name)
        assertTrue(rig.trustView.standings.isEmpty(), case.name)
    }

    private fun rigOf(
        case: ScenarioVectorCase,
        isDeviceResponder: Boolean,
    ): Rig {
        val rig = Rig(isDeviceResponder)
        val setup = case.setup
        assertTrue(setup.requireArray("trustStore").isEmpty(), case.name)
        rig.trustView.ownKeyPair = keyPairOf(setup.requireObject("identity"))
        rig.trustView.visibility =
            DeviceVisibility.entries.single { visibility -> visibility.wireName == setup.requireString("visibility") }
        rig.trustView.isPairingScreenOpen = setup.requireBoolean("pairingScreenOpen")
        rig.trustView.validPairingToken =
            setup.optionalObject("qrCode")?.let { code -> PairingToken.parse(code.requireString("token")) }
        return rig
    }

    private fun peerKeyPairOf(
        case: ScenarioVectorCase,
        name: String,
    ): StaticKeyPair =
        keyPairOf(case.setup.requireObjects("peers").single { peer -> peer.requireString("name") == name })

    private fun keyPairOf(fields: JsonObject): StaticKeyPair {
        val privateKey = fields.requireString("staticPrivateKeyHex").chunked(2)
        return StaticKeyPair.fromPrivateKey(privateKey.map { pair -> pair.toInt(16).toByte() }.toByteArray())
    }

    private fun intentOf(connect: JsonObject): ConnectionIntent =
        when (connect.requireString("connectionPurpose")) {
            "control" -> {
                ConnectionIntent.Control(connect.optionalString("pairingToken")?.let(PairingToken::parse))
            }

            "transferData" -> {
                ConnectionIntent.TransferData(
                    assertNotNull(TransferIdentifier.parse(connect.requireString("transferIdentifier"))),
                    connect.requireInteger("streamIndex").toInt(),
                )
            }

            else -> {
                ConnectionIntent.Presence
            }
        }

    private fun JsonObject.peerAction(): String? = optionalObject("peer")?.requireString("action")
}
