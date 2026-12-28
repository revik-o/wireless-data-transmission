package com.revik.wdt.crypto

import com.revik.wdt.conformance.vectors.SasVectorCase
import kotlin.test.Test
import kotlin.test.assertEquals

class SasVectorTest {
    @Test
    fun `passes the RFC 5869 cases and then the SAS vectors`() {
        val derivationCases = SasVectorCase.load("sas/hkdf-rfc5869.json").cases.map { case -> case.fields }
        val codeCases = SasVectorCase.load("sas/codes.json").cases.map { case -> case.fields }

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
        assertEquals(8, codeCases.size)
        codeCases.forEach { case ->
            val code = SasCode.fromHandshakeHash(case.bytes("handshakeHashHex"))
            assertEquals(case.requireInteger("sasNumber"), code.number.toLong())
            assertEquals(case.requireString("code"), code.digits)
            assertEquals(case.requireString("displayWithSpace"), code.displayWithSpace)
            assertEquals(case.requireString("displayWithHyphen"), code.displayWithHyphen)
        }
    }
}
