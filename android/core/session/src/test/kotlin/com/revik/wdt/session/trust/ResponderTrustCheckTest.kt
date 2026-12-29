package com.revik.wdt.session.trust

import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.network.DeviceVisibility
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull

private const val ACCEPTED_TRANSFER = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"
private const val OTHER_TRANSFER = "7f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"

class ResponderTrustCheckTest {
    private val own = StaticKeyPair.generate().fingerprint
    private val remote = StaticKeyPair.generate().fingerprint
    private val view = FakeTrustView(StaticKeyPair.generate())
    private val accepted = assertNotNull(TransferIdentifier.parse(ACCEPTED_TRANSFER))
    private val token = assertNotNull(PairingToken.parse("JBSWY3DPEHPK3PXPJBSWY3DPEE"))
    private val control = ConnectionIntent.Control(null)
    private val knownData = ConnectionIntent.TransferData(accepted, 1)
    private val otherData =
        ConnectionIntent.TransferData(assertNotNull(TransferIdentifier.parse(OTHER_TRANSFER)), 1)
    private val purposes = listOf(control, knownData, otherData, ConnectionIntent.Presence)

    private val full = SessionScope.FULL_TRUST
    private val untrusted = ErrorCode.UNTRUSTED_PEER
    private val notFound = ErrorCode.TRANSFER_NOT_FOUND

    @Test
    fun `a trusted device gets the sessions of its row`() {
        view.visibility = DeviceVisibility.HIDDEN
        view.acceptedTransfers[remote] = setOf(accepted)
        val rows =
            mapOf(
                PeerStanding.TRUSTED_BY_PAIRING to listOf<Any>(full, full, notFound, full),
                PeerStanding.TRUSTED_FROM_OFFER to listOf<Any>(full, full, notFound, untrusted),
            )
        rows.forEach { (standing, expected) ->
            view.standings[remote] = standing

            assertEquals(expected, purposes.map(::outcomeOf), standing.name)
        }
    }

    @Test
    fun `an unknown device gets the first matching row and only a control session`() {
        val refused = listOf<Any>(untrusted, untrusted, untrusted)
        listOf(
            Triple(DeviceVisibility.EVERYONE, true, SessionScope.UNKNOWN_VISIBLE_TO_EVERYONE),
            Triple(DeviceVisibility.TRUSTED_ONLY, true, SessionScope.UNKNOWN_PAIRING_SCREEN_OPEN),
            Triple(DeviceVisibility.HIDDEN, false, SessionScope.UNKNOWN_WITH_ACCEPTED_TRANSFER),
        ).forEach { (visibility, isPairingScreenOpen, scope) ->
            view.visibility = visibility
            view.isPairingScreenOpen = isPairingScreenOpen
            view.acceptedTransfers[remote] = setOf(accepted)

            assertEquals(listOf<Any>(scope) + refused, purposes.map(::outcomeOf), scope.name)
        }
        view.acceptedTransfers.clear()
        listOf(DeviceVisibility.TRUSTED_ONLY, DeviceVisibility.HIDDEN).forEach { visibility ->
            view.visibility = visibility

            assertEquals(listOf<Any>(untrusted) + refused, purposes.map(::outcomeOf), visibility.name)
        }
    }

    @Test
    fun `only the valid token admits an unknown device by token and never a trusted one`() {
        view.isPairingScreenOpen = true
        val carrying = ConnectionIntent.Control(token)
        val foreign = assertNotNull(PairingToken.parse("KBSWY3DPEHPK3PXPJBSWY3DPEE"))

        assertNull(admissionOf(carrying).admittedPairingToken)
        view.validPairingToken = foreign
        assertNull(admissionOf(carrying).admittedPairingToken)
        view.validPairingToken = token
        assertEquals(token, admissionOf(carrying).admittedPairingToken)
        assertNull(admissionOf(control).admittedPairingToken)
        view.standings[remote] = PeerStanding.TRUSTED_BY_PAIRING
        assertNull(admissionOf(carrying).admittedPairingToken)
    }

    @Test
    fun `the own key is refused before every other question even with the valid token`() {
        view.standings[own] = PeerStanding.TRUSTED_BY_PAIRING
        view.validPairingToken = token
        view.isPairingScreenOpen = true
        var questions = 0
        view.onStandingOf = { fingerprint -> questions++ }

        val decision = check().decide(own, own, ConnectionIntent.Control(token))

        assertEquals(TrustDecision.Refused(untrusted, isStranger = true), decision)
        assertEquals(0, questions)
    }

    @Test
    fun `a removal or an identity reset during the check refuses the peer`() {
        listOf<() -> Unit>({ view.revoke(remote) }, view::resetIdentity).forEach { change ->
            listOf(control, otherData).forEach { intent ->
                view.standings[remote] = PeerStanding.TRUSTED_BY_PAIRING
                view.onStandingOf = { fingerprint -> change() }

                assertEquals(TrustDecision.Refused(untrusted, isStranger = false), decide(intent))
            }
        }
    }

    @Test
    fun `an admission records what the session compares later`() {
        view.revoke(remote)
        view.identityGeneration = 7
        view.standings[remote] = PeerStanding.TRUSTED_FROM_OFFER

        val admission = admissionOf(control)

        val recorded = listOf(admission.admittedStanding, admission.identityGeneration, admission.revocationCount)
        assertEquals(listOf<Any>(PeerStanding.TRUSTED_FROM_OFFER, 7L, 1L), recorded)
    }

    private fun check() = ResponderTrustCheck(TrustObservation.startingNow(view, ExpectedPeer.Unverified))

    private fun decide(intent: ConnectionIntent) = check().decide(remote, own, intent)

    private fun admissionOf(intent: ConnectionIntent): TrustAdmission =
        (decide(intent) as TrustDecision.Admitted).admission

    private fun outcomeOf(intent: ConnectionIntent): Any =
        when (val decision = decide(intent)) {
            is TrustDecision.Admitted -> decision.admission.scope
            is TrustDecision.Refused -> decision.errorCode
        }
}
