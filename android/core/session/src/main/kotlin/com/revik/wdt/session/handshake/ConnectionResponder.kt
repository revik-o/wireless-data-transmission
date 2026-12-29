package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.ResponderHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentDecoder
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.LocalTrustView
import com.revik.wdt.session.trust.ResponderTrustCheck
import com.revik.wdt.session.trust.TrustDecision
import com.revik.wdt.session.trust.TrustObservation

class ConnectionResponder private constructor(
    private val attempt: HandshakeAttempt,
    private val trustView: LocalTrustView,
    private val isServing: Boolean,
    private val decodeIntent: (ByteArray) -> ConnectionIntent,
) {
    suspend fun exchange(): CompletedExchange = attempt.run(::exchangeOver)

    private fun exchangeOver(wire: HandshakeWire): CompletedExchange {
        val observation = TrustObservation.startingNow(trustView, ExpectedPeer.Unverified)
        val staticKeyPair = trustView.staticKeyPair
        val initiatorPreamble = wire.readPreamble()
        val answer = Preamble.answer(initiatorPreamble, isServing)
        wire.writePreamble(answer.bytes)
        answer.refusal?.let { refusal -> wire.closeRefused(refusal, isPeerEndAwaited = true) }
        val prologue = HandshakePrologue.compose(initiatorPreamble, answer.bytes)
        val (handshakeResult, connectionIntent) = exchangeMessages(wire, staticKeyPair, prologue)
        wire.requireStillWanted()
        val check = ResponderTrustCheck(observation)
        val remoteFingerprint = handshakeResult.remoteFingerprint
        return when (val decision = check.decide(remoteFingerprint, staticKeyPair.fingerprint, connectionIntent)) {
            is TrustDecision.Admitted -> {
                CompletedExchange
                    .builder()
                    .handshakeResult(handshakeResult)
                    .connectionIntent(connectionIntent)
                    .admission(decision.admission)
                    .build()
            }

            is TrustDecision.Refused -> {
                refuse(wire, handshakeResult, decision)
            }
        }
    }

    private fun refuse(
        wire: HandshakeWire,
        handshakeResult: HandshakeResult,
        decision: TrustDecision.Refused,
    ): Nothing {
        val message = ErrorMessage.builder().code(decision.errorCode).build()
        val record = RecordCodec.encode(Record.ControlMessage(ControlMessageEncoder.encode(message)))
        val ciphers = wire.owning(handshakeResult.transportKeys.takeCiphers())
        handshakeResult.close()
        wire.refusalClose().sendingLastRecord(
            refusal = SessionFailure.RefusedLocally(decision.errorCode),
            frame = ciphers.sendingCipher.encryptFrame(record),
            isStranger = decision.isStranger,
            spent = ciphers,
        )
    }

    private fun exchangeMessages(
        wire: HandshakeWire,
        staticKeyPair: StaticKeyPair,
        prologue: HandshakePrologue,
    ): Pair<HandshakeResult, ConnectionIntent> =
        wire.owning(ResponderHandshake.start(staticKeyPair, prologue)).use { noise ->
            noise.readFirstMessage(wire.readMessage(HandshakeMessage.FIRST))
            wire.writeMessage(noise.writeSecondMessage())
            val payload = noise.readThirdMessage(wire.readMessage(HandshakeMessage.THIRD))
            val connectionIntent = payload.wipedAfter(decodeIntent)
            wire.owning(noise.split()) to connectionIntent
        }

    class Builder {
        private var attempt: HandshakeAttempt? = null
        private var trustView: LocalTrustView? = null
        private var isServing = true
        private var decodeIntent: (ByteArray) -> ConnectionIntent = ConnectionIntentDecoder::decode

        fun attempt(attempt: HandshakeAttempt) = apply { this.attempt = attempt }

        fun trustView(trustView: LocalTrustView) = apply { this.trustView = trustView }

        fun isServing(isServing: Boolean) = apply { this.isServing = isServing }

        internal fun decodeIntent(decodeIntent: (ByteArray) -> ConnectionIntent) =
            apply { this.decodeIntent = decodeIntent }

        fun build() =
            ConnectionResponder(
                attempt = requireNotNull(attempt) { "attempt is required" },
                trustView = requireNotNull(trustView) { "trustView is required" },
                isServing = isServing,
                decodeIntent = decodeIntent,
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
