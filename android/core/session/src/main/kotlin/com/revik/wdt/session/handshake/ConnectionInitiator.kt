package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.InitiatorHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure

class ConnectionInitiator private constructor(
    private val attempt: HandshakeAttempt,
    private val staticKeyPair: StaticKeyPair,
    private val connectionIntent: ConnectionIntent,
    private val trustPoint: InitiatorTrustPoint,
) {
    suspend fun exchange(): CompletedExchange = attempt.run(::exchangeOver)

    private fun exchangeOver(wire: HandshakeWire): CompletedExchange {
        val intentPayload = ConnectionIntentEncoder.encode(connectionIntent)
        val preamble = Preamble.initiator()
        wire.writePreamble(preamble)
        val answer = Preamble.read(wire.readPreamble())
        answer.refusal?.let { refusal -> wire.closeRefused(refusal, isPeerEndAwaited = false) }
        val prologue = HandshakePrologue.compose(preamble, answer.bytes)
        return wire.owning(InitiatorHandshake.start(staticKeyPair, prologue)).use { noise ->
            wire.writeMessage(noise.writeFirstMessage())
            val remoteFingerprint = noise.readSecondMessage(wire.readMessage(HandshakeMessage.SECOND))
            wire.requireStillWanted()
            trustPoint.refusalOf(remoteFingerprint)?.let { refusal ->
                if (refusal is SessionFailure.RefusedLocally) wire.closeRefused(refusal, isPeerEndAwaited = false)
                throw SessionException(refusal)
            }
            wire.writeMessage(noise.writeThirdMessage(intentPayload))
            CompletedExchange(wire.owning(noise.split()), connectionIntent)
        }
    }

    class Builder {
        private var attempt: HandshakeAttempt? = null
        private var staticKeyPair: StaticKeyPair? = null
        private var connectionIntent: ConnectionIntent? = null
        private var trustPoint: InitiatorTrustPoint? = null

        fun attempt(attempt: HandshakeAttempt) = apply { this.attempt = attempt }

        fun staticKeyPair(staticKeyPair: StaticKeyPair) = apply { this.staticKeyPair = staticKeyPair }

        fun connectionIntent(connectionIntent: ConnectionIntent) = apply { this.connectionIntent = connectionIntent }

        fun trustPoint(trustPoint: InitiatorTrustPoint) = apply { this.trustPoint = trustPoint }

        fun build() =
            ConnectionInitiator(
                attempt = requireNotNull(attempt) { "attempt is required" },
                staticKeyPair = requireNotNull(staticKeyPair) { "staticKeyPair is required" },
                connectionIntent = requireNotNull(connectionIntent) { "connectionIntent is required" },
                trustPoint = requireNotNull(trustPoint) { "trustPoint is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
