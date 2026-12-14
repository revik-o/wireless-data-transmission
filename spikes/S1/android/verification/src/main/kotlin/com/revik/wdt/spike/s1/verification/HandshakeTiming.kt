package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.contract.SpikeContract
import com.revik.wdt.spike.s1.noise.HandshakeRole
import com.revik.wdt.spike.s1.noise.HandshakeState
import com.revik.wdt.spike.s1.noise.NoiseKeyPair
import java.security.SecureRandom

class HandshakeTiming(private val settings: ThroughputSettings) {
    private val secureRandom = SecureRandom()

    fun measureMedianMilliseconds(): Double {
        repeat(settings.handshakeWarmUpRuns) { warmUpIndex -> runOnce() }
        val durations = (0 until settings.handshakeRuns).map { runIndex -> runOnce() }
        return MedianCalculator.median(durations)
    }

    fun measureStaticKeyGenerationMedianMilliseconds(): Double {
        val durations =
            (0 until settings.handshakeRuns).map { runIndex ->
                val start = System.nanoTime()
                NoiseKeyPair.generate(secureRandom)
                (System.nanoTime() - start) / NANOSECONDS_PER_MILLISECOND
            }
        return MedianCalculator.median(durations)
    }

    private fun runOnce(): Double {
        val initiator = newHandshake(HandshakeRole.INITIATOR)
        val responder = newHandshake(HandshakeRole.RESPONDER)
        val start = System.nanoTime()
        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        initiator.readMessage(responder.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        responder.readMessage(initiator.writeMessage(SpikeContract.EMPTY_PAYLOAD))
        initiator.split()
        responder.split()
        return (System.nanoTime() - start) / NANOSECONDS_PER_MILLISECOND
    }

    private fun newHandshake(role: HandshakeRole): HandshakeState =
        HandshakeState.builder()
            .role(role)
            .prologue(SpikeContract.PROLOGUE)
            .localStaticKeyPair(NoiseKeyPair.generate(secureRandom))
            .secureRandom(secureRandom)
            .build()

    private companion object {
        const val NANOSECONDS_PER_MILLISECOND = 1_000_000.0
    }
}
