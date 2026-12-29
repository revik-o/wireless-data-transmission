package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.ResponderHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.intent.ConnectionIntentDecoder
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure

class ConnectionResponder private constructor(
    private val attempt: HandshakeAttempt,
    private val staticKeyPair: StaticKeyPair,
    private val trustPoint: ResponderTrustPoint,
    private val isServing: Boolean,
) {
    suspend fun exchange(): CompletedExchange = attempt.run(::exchangeOver)

    private fun exchangeOver(wire: HandshakeWire): CompletedExchange {
        val initiatorPreamble = wire.readPreamble()
        val answer = Preamble.answer(initiatorPreamble, isServing)
        wire.writePreamble(answer.bytes)
        answer.refusal?.let { refusal -> wire.closeRefused(refusal, isPeerEndAwaited = true) }
        val prologue = HandshakePrologue.compose(initiatorPreamble, answer.bytes)
        return wire.owning(ResponderHandshake.start(staticKeyPair, prologue)).use { noise ->
            noise.readFirstMessage(wire.readMessage(HandshakeMessage.FIRST))
            wire.writeMessage(noise.writeSecondMessage())
            val payload = noise.readThirdMessage(wire.readMessage(HandshakeMessage.THIRD))
            val connectionIntent = ConnectionIntentDecoder.decode(payload)
            val handshakeResult = wire.owning(noise.split())
            wire.requireStillWanted()
            trustPoint.refusalOf(handshakeResult.remoteFingerprint, connectionIntent)?.let { errorCode ->
                throw SessionException(SessionFailure.RefusedLocally(errorCode))
            }
            CompletedExchange(handshakeResult, connectionIntent)
        }
    }

    class Builder {
        private var attempt: HandshakeAttempt? = null
        private var staticKeyPair: StaticKeyPair? = null
        private var trustPoint: ResponderTrustPoint? = null
        private var isServing = true

        fun attempt(attempt: HandshakeAttempt) = apply { this.attempt = attempt }

        fun staticKeyPair(staticKeyPair: StaticKeyPair) = apply { this.staticKeyPair = staticKeyPair }

        fun trustPoint(trustPoint: ResponderTrustPoint) = apply { this.trustPoint = trustPoint }

        fun isServing(isServing: Boolean) = apply { this.isServing = isServing }

        fun build() =
            ConnectionResponder(
                attempt = requireNotNull(attempt) { "attempt is required" },
                staticKeyPair = requireNotNull(staticKeyPair) { "staticKeyPair is required" },
                trustPoint = requireNotNull(trustPoint) { "trustPoint is required" },
                isServing = isServing,
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
