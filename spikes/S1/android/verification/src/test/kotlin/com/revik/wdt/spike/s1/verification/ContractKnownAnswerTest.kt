package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.contract.SpikeContract
import com.revik.wdt.spike.s1.noise.HandshakeRole
import com.revik.wdt.spike.s1.noise.HandshakeState
import com.revik.wdt.spike.s1.noise.HexCodec
import com.revik.wdt.spike.s1.noise.NoiseKeyPair
import kotlin.test.Test
import kotlin.test.assertEquals

class ContractKnownAnswerTest {
    private fun newHandshake(role: HandshakeRole, staticPrivateKey: String, ephemeralPrivateKey: String): HandshakeState =
        HandshakeState.builder()
            .role(role)
            .prologue(SpikeContract.PROLOGUE)
            .localStaticKeyPair(NoiseKeyPair.fromPrivateKey(HexCodec.decode(staticPrivateKey)))
            .secureRandom(ScriptedSecureRandom(HexCodec.decode(ephemeralPrivateKey)))
            .build()

    @Test
    fun `the contract handshake with fixed keys produces the handshake hash that the Rust peer expects`() {
        val initiator = newHandshake(HandshakeRole.INITIATOR, INITIATOR_STATIC_PRIVATE_KEY, INITIATOR_EPHEMERAL_PRIVATE_KEY)
        val responder = newHandshake(HandshakeRole.RESPONDER, RESPONDER_STATIC_PRIVATE_KEY, RESPONDER_EPHEMERAL_PRIVATE_KEY)

        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        initiator.readMessage(responder.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))

        assertEquals(EXPECTED_HANDSHAKE_HASH, HexCodec.encode(initiator.handshakeHash))
        assertEquals(EXPECTED_HANDSHAKE_HASH, HexCodec.encode(responder.handshakeHash))
    }

    private companion object {
        const val INITIATOR_STATIC_PRIVATE_KEY = "e61ef9919cde45dd5f82166404bd08e38bceb5dfdfded0a34c8df7ed542214d1"
        const val INITIATOR_EPHEMERAL_PRIVATE_KEY = "893e28b9dc6ca8d611ab664754b8ceb7bac5117349a4439a6b0569da977c464a"
        const val RESPONDER_STATIC_PRIVATE_KEY = "4a3acbfdb163dec651dfa3194dece676d437029c62a408b4c5ea9114246e4893"
        const val RESPONDER_EPHEMERAL_PRIVATE_KEY = "bbdb4cdbd309f1a1f2e1456967fe288cadd6f712d65dc7b7793d5e63da6b375b"
        const val EXPECTED_HANDSHAKE_HASH = "57d44ff0cc9b2f5d043acabe138422033bb63a6ff4900656a2590734ba9b4ce3"
    }
}
