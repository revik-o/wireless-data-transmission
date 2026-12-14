package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.contract.SpikeContract
import com.revik.wdt.spike.s1.noise.HandshakeRole
import com.revik.wdt.spike.s1.noise.HandshakeState
import com.revik.wdt.spike.s1.noise.NoiseException
import com.revik.wdt.spike.s1.noise.NoiseKeyPair
import java.security.SecureRandom
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertFailsWith

class HandshakeBehaviorTest {
    private val secureRandom = SecureRandom()

    private fun newHandshake(
        role: HandshakeRole,
        prologue: ByteArray = SpikeContract.PROLOGUE,
        staticKeyPair: NoiseKeyPair = NoiseKeyPair.generate(secureRandom),
    ): HandshakeState =
        HandshakeState.builder()
            .role(role)
            .prologue(prologue)
            .localStaticKeyPair(staticKeyPair)
            .secureRandom(secureRandom)
            .build()

    private fun completeHandshake(initiator: HandshakeState, responder: HandshakeState) {
        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        initiator.readMessage(responder.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))
    }

    @Test
    fun `both sides derive the same handshake hash and exchange static keys`() {
        val initiatorKeyPair = NoiseKeyPair.generate(secureRandom)
        val responderKeyPair = NoiseKeyPair.generate(secureRandom)
        val initiator = newHandshake(HandshakeRole.INITIATOR, staticKeyPair = initiatorKeyPair)
        val responder = newHandshake(HandshakeRole.RESPONDER, staticKeyPair = responderKeyPair)

        completeHandshake(initiator, responder)

        assertContentEquals(initiator.handshakeHash, responder.handshakeHash)
        assertContentEquals(responderKeyPair.publicKey, initiator.remoteStaticPublicKey)
        assertContentEquals(initiatorKeyPair.publicKey, responder.remoteStaticPublicKey)
    }

    @Test
    fun `transport messages flow both ways after the handshake`() {
        val initiator = newHandshake(HandshakeRole.INITIATOR)
        val responder = newHandshake(HandshakeRole.RESPONDER)
        completeHandshake(initiator, responder)
        val initiatorTransport = initiator.split()
        val responderTransport = responder.split()

        val toResponder = responderTransport.decrypt(initiatorTransport.encrypt(SpikeContract.PING_MESSAGE))
        val toInitiator = initiatorTransport.decrypt(responderTransport.encrypt(SpikeContract.PONG_MESSAGE))

        assertContentEquals(SpikeContract.PING_MESSAGE, toResponder)
        assertContentEquals(SpikeContract.PONG_MESSAGE, toInitiator)
    }

    @Test
    fun `a different prologue fails the handshake`() {
        val initiator = newHandshake(HandshakeRole.INITIATOR)
        val responder = newHandshake(HandshakeRole.RESPONDER, prologue = "other".toByteArray())

        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        val secondMessage = responder.writeMessage(SpikeContract.EMPTY_PAYLOAD)

        assertFailsWith<NoiseException> { initiator.readMessage(secondMessage) }
    }

    @Test
    fun `a tampered transport message ends the session and a later valid message is refused`() {
        val initiator = newHandshake(HandshakeRole.INITIATOR)
        val responder = newHandshake(HandshakeRole.RESPONDER)
        completeHandshake(initiator, responder)
        val initiatorTransport = initiator.split()
        val responderTransport = responder.split()
        val ciphertext = initiatorTransport.encrypt(SpikeContract.PING_MESSAGE)
        val tampered = ciphertext.copyOf().also { copy -> copy[0] = (copy[0].toInt() xor 1).toByte() }

        assertFailsWith<NoiseException> { responderTransport.decrypt(tampered) }

        assertFailsWith<IllegalStateException> { responderTransport.decrypt(ciphertext) }
    }

    @Test
    fun `writing out of turn is refused`() {
        val responder = newHandshake(HandshakeRole.RESPONDER)

        assertFailsWith<IllegalStateException> { responder.writeMessage(SpikeContract.EMPTY_PAYLOAD) }
    }
}
