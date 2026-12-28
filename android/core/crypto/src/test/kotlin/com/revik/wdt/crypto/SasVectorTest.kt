package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.SasVectorCase
import com.revik.wdt.protocol.message.PairingFailureReason
import kotlin.test.Test
import kotlin.test.assertEquals

class SasVectorTest {
    @Test
    fun `passes the RFC 5869 cases and then the SAS vectors`() {
        val derivationCases = fieldsOf("sas/hkdf-rfc5869.json")
        val codeCases = fieldsOf("sas/codes.json")

        assertEquals(3, derivationCases.size)
        derivationCases.forEach { case ->
            val output =
                HkdfSha256.derive(
                    case.bytes("inputKeyMaterialHex"),
                    case.bytes("saltHex"),
                    case.bytes("infoHex"),
                    case.requireInteger("length").toInt(),
                )
            assertEquals(case.requireString("outputKeyMaterialHex"), output.hex())
        }
        assertEquals(12, codeCases.size)
        codeCases.forEach { case -> assertCode(case) }
    }

    @Test
    fun `passes the commitment checks of the initiator`() {
        val cases = fieldsOf("sas/commitment-checks.json")

        cases.forEach { case ->
            val awaitingReveal =
                SasInitiator(case.bytes("handshakeHashHex"), FixedRandom(nonceOf(1)))
                    .acceptCommitment(case.bytes("commitmentHex"))
            val check = { awaitingReveal.checkReveal(case.bytes("responderNonceHex")) }
            if (case.requireString("expected") == "valid") {
                assertEquals(6, check().digits.length)
            } else {
                assertEquals(PairingFailureReason.SAS_MISMATCH.wireName, case.requireString("pairingFailureReason"))
                assertCryptoFailure(CryptoFailure.SAS_COMMITMENT_MISMATCH, check)
                assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED, check)
            }
        }
        assertEquals(
            mapOf("valid" to 2, "refused" to 10),
            cases.groupingBy { case -> case.requireString("expected") }.eachCount(),
        )
    }

    private fun assertCode(case: JsonObject) {
        val handshakeHash = case.bytes("handshakeHashHex")
        val responderNonce = case.bytes("responderNonceHex")
        val initiatorNonce = case.bytes("initiatorNonceHex")
        val responder = SasResponder(handshakeHash, FixedRandom(responderNonce))
        val awaitingReveal =
            SasInitiator(handshakeHash, FixedRandom(initiatorNonce)).acceptCommitment(responder.commitment)
        val opening = responder.reveal(awaitingReveal.initiatorNonce)

        assertEquals(case.requireString("commitmentHex"), responder.commitment.hex())
        assertEquals(
            case.requireString("sasBytesHex"),
            SasCode.deriveBytes(handshakeHash, responderNonce, initiatorNonce).hex(),
        )
        listOf(opening.code, awaitingReveal.checkReveal(opening.responderNonce)).forEach { code ->
            assertEquals(case.requireInteger("sasNumber"), code.number.toLong())
            assertEquals(case.requireString("code"), code.digits)
            assertEquals(case.requireString("displayWithSpace"), code.displayWithSpace)
            assertEquals(case.requireString("displayWithHyphen"), code.displayWithHyphen)
        }
    }

    private fun fieldsOf(path: String) = SasVectorCase.load(path).cases.map { case -> case.fields }
}
