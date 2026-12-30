package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.ResponderHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentDecoder
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.LocalTrustView
import com.revik.wdt.session.trust.ResponderTrustCheck
import com.revik.wdt.session.trust.TrustDecision
import com.revik.wdt.session.trust.TrustObservation

class ConnectionResponder private constructor(
    private val attempt: HandshakeAttempt,
    private val trustView: LocalTrustView,
    private val localDeviceHello: DeviceHello,
    private val isServing: Boolean,
    private val decodeIntent: (ByteArray) -> ConnectionIntent,
) {
    suspend fun exchange(takeOver: (EstablishedHandshake) -> Unit) = attempt.run(::exchangeOver, takeOver)

    private fun exchangeOver(wire: HandshakeWire): EstablishedHandshake {
        val observation = TrustObservation.startingNow(trustView, ExpectedPeer.Unverified)
        val initiatorPreamble = wire.readPreamble()
        val answer = Preamble.answer(initiatorPreamble, isServing)
        answer.refusal?.let { refusal -> wire.refusalClose().sendingPreambleRefusal(refusal, answer.bytes) }
        wire.write(answer.bytes)
        val prologue = HandshakePrologue.compose(initiatorPreamble, answer.bytes)
        val staticKeyPair = wire.owning(trustView.copyStaticKeyPair())
        val (handshakeResult, connectionIntent) = exchangeMessages(wire, staticKeyPair, prologue)
        wire.requireStillWanted()
        val check = ResponderTrustCheck(observation)
        val remoteFingerprint = handshakeResult.remoteFingerprint
        val decision = check.decide(remoteFingerprint, staticKeyPair.fingerprint, connectionIntent)
        val secured = SecuredHandshake(wire, handshakeResult, observation)
        return when (decision) {
            is TrustDecision.Admitted -> {
                val terms =
                    EstablishedHandshake
                        .builder()
                        .ownFingerprint(staticKeyPair.fingerprint)
                        .connectionIntent(connectionIntent)
                val version = answer.selectedVersion
                secured.establish(ConnectionRole.RESPONDER, decision.admission, terms, localDeviceHello, version)
            }

            is TrustDecision.Refused -> {
                secured.refuse(decision.errorCode, decision.isStranger)
            }
        }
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
            wire.dispose(staticKeyPair)
            wire.owning(noise.split()) to connectionIntent
        }

    class Builder {
        private var attempt: HandshakeAttempt? = null
        private var trustView: LocalTrustView? = null
        private var localDeviceHello: DeviceHello? = null
        private var isServing = true
        private var decodeIntent: (ByteArray) -> ConnectionIntent = ConnectionIntentDecoder::decode

        fun attempt(attempt: HandshakeAttempt) = apply { this.attempt = attempt }

        fun trustView(trustView: LocalTrustView) = apply { this.trustView = trustView }

        fun localDeviceHello(localDeviceHello: DeviceHello) = apply { this.localDeviceHello = localDeviceHello }

        fun isServing(isServing: Boolean) = apply { this.isServing = isServing }

        internal fun decodeIntent(decodeIntent: (ByteArray) -> ConnectionIntent) =
            apply { this.decodeIntent = decodeIntent }

        fun build() =
            ConnectionResponder(
                attempt = requireNotNull(attempt) { "attempt is required" },
                trustView = requireNotNull(trustView) { "trustView is required" },
                localDeviceHello = Preamble.requireHighestVersion(localDeviceHello),
                isServing = isServing,
                decodeIntent = decodeIntent,
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
