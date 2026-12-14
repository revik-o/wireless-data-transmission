package com.revik.wdt.spike.s1.contract

import com.revik.wdt.spike.s1.noise.HandshakeRole
import com.revik.wdt.spike.s1.noise.HandshakeState
import com.revik.wdt.spike.s1.noise.NoiseKeyPair
import java.security.SecureRandom

class NoiseHandshakeDriver(private val secureRandom: SecureRandom) {
    fun initiate(channel: FramedChannel): SecureSession {
        val handshakeState = newHandshakeState(HandshakeRole.INITIATOR)
        channel.writeFrame(handshakeState.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        handshakeState.readMessage(channel.readFrame())
        channel.writeFrame(handshakeState.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        return SecureSession(channel, handshakeState.split())
    }

    fun respond(channel: FramedChannel): SecureSession {
        val handshakeState = newHandshakeState(HandshakeRole.RESPONDER)
        handshakeState.readMessage(channel.readFrame())
        channel.writeFrame(handshakeState.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        handshakeState.readMessage(channel.readFrame())
        return SecureSession(channel, handshakeState.split())
    }

    private fun newHandshakeState(role: HandshakeRole): HandshakeState =
        HandshakeState.builder()
            .role(role)
            .prologue(SpikeContract.PROLOGUE)
            .localStaticKeyPair(NoiseKeyPair.generate(secureRandom))
            .secureRandom(secureRandom)
            .build()
}
