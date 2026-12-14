package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.contract.SpikeContract
import com.revik.wdt.spike.s1.noise.HandshakeRole
import com.revik.wdt.spike.s1.noise.HandshakeState
import com.revik.wdt.spike.s1.noise.HexCodec
import com.revik.wdt.spike.s1.noise.NoiseException
import com.revik.wdt.spike.s1.noise.NoiseKeyPair
import com.revik.wdt.spike.s1.noise.X25519KeyAgreement
import java.security.SecureRandom
import kotlin.test.Test
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

class LowOrderPublicKeyTest {
    private val secureRandom = SecureRandom()
    private val allZeroPublicKey = ByteArray(32)

    private fun newHandshake(role: HandshakeRole, staticKeyPair: NoiseKeyPair = NoiseKeyPair.generate(secureRandom)): HandshakeState =
        HandshakeState.builder()
            .role(role)
            .prologue(SpikeContract.PROLOGUE)
            .localStaticKeyPair(staticKeyPair)
            .secureRandom(secureRandom)
            .build()

    @Test
    fun `the key agreement rejects every known low order point`() {
        val lowOrderPoints =
            listOf(
                "0000000000000000000000000000000000000000000000000000000000000000",
                "0100000000000000000000000000000000000000000000000000000000000000",
                "e0eb7a7c3b41b8ae1656e3faf19fc46ada098deb9c32b1fd866205165f49b800",
                "5f9c95bca3508c24b1d0b1559c83ef5b04445cc4581c8e86d8224eddd09f1157",
                "ecffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff7f",
            )
        val privateKey = NoiseKeyPair.generate(secureRandom).privateKey

        lowOrderPoints.forEach { lowOrderPoint ->
            assertFailsWith<NoiseException>(lowOrderPoint) { X25519KeyAgreement.calculate(privateKey, HexCodec.decode(lowOrderPoint)) }
        }
    }

    @Test
    fun `the responder fails at the ee step of its second message when the initiator sends an all zero ephemeral key`() {
        val responder = newHandshake(HandshakeRole.RESPONDER)

        responder.readMessage(allZeroPublicKey)
        val failure = assertFailsWith<NoiseException> { responder.writeMessage(SpikeContract.EMPTY_PAYLOAD) }

        assertTrue(failure.message.orEmpty().contains("X25519"))
        assertFailsWith<IllegalStateException> { responder.writeMessage(SpikeContract.EMPTY_PAYLOAD) }
    }

    @Test
    fun `the initiator fails at the ee step when reading a second message with an all zero ephemeral key`() {
        val initiator = newHandshake(HandshakeRole.INITIATOR)
        initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD)

        val failure = assertFailsWith<NoiseException> { initiator.readMessage(ByteArray(SECOND_MESSAGE_BYTES)) }

        assertTrue(failure.message.orEmpty().contains("X25519"))
        assertFailsWith<IllegalStateException> { initiator.readMessage(ByteArray(SECOND_MESSAGE_BYTES)) }
    }

    @Test
    fun `the responder fails at the se step of the third message when the initiator static key is the all zero point`() {
        val hostileStaticKeyPair = NoiseKeyPair(NoiseKeyPair.generate(secureRandom).privateKey, allZeroPublicKey)
        val initiator = newHandshake(HandshakeRole.INITIATOR, hostileStaticKeyPair)
        val responder = newHandshake(HandshakeRole.RESPONDER)
        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        initiator.readMessage(responder.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        val thirdMessage = initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD)

        val failure = assertFailsWith<NoiseException> { responder.readMessage(thirdMessage) }

        assertTrue(failure.message.orEmpty().contains("X25519"))
        assertFailsWith<IllegalStateException> { responder.readMessage(thirdMessage) }
    }

    private companion object {
        const val SECOND_MESSAGE_BYTES = 96
    }
}
