package com.revik.wdt.spike.s3.connection

import com.revik.wdt.spike.s3.noise.HandshakeRole
import com.revik.wdt.spike.s3.noise.HandshakeState
import com.revik.wdt.spike.s3.noise.NoiseKeyPair
import com.revik.wdt.spike.s3.noise.NoiseTransport
import com.revik.wdt.spike.s3.wire.SpikeContract
import java.security.SecureRandom

class NoiseHandshakeDriver(private val secureRandom: SecureRandom = SecureRandom()) {
    fun initiate(channel: FramedChannel): NoiseTransport {
        val handshakeState = newHandshakeState(HandshakeRole.INITIATOR)
        channel.writeFrame(handshakeState.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        handshakeState.readMessage(channel.readFrame())
        channel.writeFrame(handshakeState.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        return handshakeState.split()
    }

    fun respond(channel: FramedChannel): NoiseTransport {
        val handshakeState = newHandshakeState(HandshakeRole.RESPONDER)
        handshakeState.readMessage(channel.readFrame())
        channel.writeFrame(handshakeState.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        handshakeState.readMessage(channel.readFrame())
        return handshakeState.split()
    }

    private fun newHandshakeState(role: HandshakeRole): HandshakeState =
        HandshakeState.builder()
            .role(role)
            .prologue(SpikeContract.PROLOGUE)
            .localStaticKeyPair(NoiseKeyPair.generate(secureRandom))
            .secureRandom(secureRandom)
            .build()
}
