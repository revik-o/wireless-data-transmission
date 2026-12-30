package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeMessage
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.crypto.InitiatorHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.intent.ConnectionIntentEncoder
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.ExpectedPeer
import com.revik.wdt.session.trust.InitiatorTrustCheck
import com.revik.wdt.session.trust.TrustAdmission
import com.revik.wdt.session.trust.TrustObservation

class ConnectionInitiator private constructor(
    private val attempt: HandshakeAttempt,
    private val connectionIntent: ConnectionIntent,
    private val trustObservation: TrustObservation,
    private val localDeviceHello: DeviceHello,
    private val encodeIntent: (ConnectionIntent) -> ByteArray,
) {
    suspend fun exchange(takeOver: (EstablishedHandshake) -> Unit) = attempt.run(::exchangeOver, takeOver)

    private fun exchangeOver(wire: HandshakeWire): EstablishedHandshake {
        val preamble = Preamble.initiator()
        wire.write(preamble)
        val answer = Preamble.read(wire.readPreamble())
        answer.refusal?.let { refusal -> wire.closeRefused(refusal) }
        val prologue = HandshakePrologue.compose(preamble, answer.bytes)
        val staticKeyPair = wire.owning(trustObservation.trustView.copyStaticKeyPair())
        val (handshakeResult, admission) = exchangeMessages(wire, staticKeyPair, prologue)
        val terms =
            EstablishedHandshake
                .builder()
                .ownFingerprint(staticKeyPair.fingerprint)
                .connectionIntent(connectionIntent)
        return SecuredHandshake(wire, handshakeResult, trustObservation)
            .establish(ConnectionRole.INITIATOR, admission, terms, localDeviceHello, answer.selectedVersion)
    }

    private fun exchangeMessages(
        wire: HandshakeWire,
        staticKeyPair: StaticKeyPair,
        prologue: HandshakePrologue,
    ): Pair<HandshakeResult, TrustAdmission> =
        wire.owning(InitiatorHandshake.start(staticKeyPair, prologue)).use { noise ->
            wire.writeMessage(noise.writeFirstMessage())
            val remoteFingerprint = noise.readSecondMessage(wire.readMessage(HandshakeMessage.SECOND))
            wire.requireStillWanted()
            val untrusted = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)
            val admission =
                InitiatorTrustCheck(trustObservation)
                    .admissionOf(remoteFingerprint, staticKeyPair.fingerprint, connectionIntent)
                    ?: wire.closeRefused(untrusted)
            encodeIntent(connectionIntent).wipedAfter { payload ->
                wire.writeMessage(noise.writeThirdMessage(payload))
            }
            wire.dispose(staticKeyPair)
            wire.owning(noise.split()) to admission
        }

    class Builder {
        private var attempt: HandshakeAttempt? = null
        private var connectionIntent: ConnectionIntent? = null
        private var trustObservation: TrustObservation? = null
        private var localDeviceHello: DeviceHello? = null
        private var encodeIntent: (ConnectionIntent) -> ByteArray = ConnectionIntentEncoder::encode

        fun attempt(attempt: HandshakeAttempt) = apply { this.attempt = attempt }

        fun connectionIntent(connectionIntent: ConnectionIntent) = apply { this.connectionIntent = connectionIntent }

        fun trustObservation(trustObservation: TrustObservation) = apply { this.trustObservation = trustObservation }

        fun localDeviceHello(localDeviceHello: DeviceHello) = apply { this.localDeviceHello = localDeviceHello }

        internal fun encodeIntent(encodeIntent: (ConnectionIntent) -> ByteArray) =
            apply { this.encodeIntent = encodeIntent }

        fun build(): ConnectionInitiator {
            val intent = requireNotNull(connectionIntent) { "connectionIntent is required" }
            val observation = requireNotNull(trustObservation) { "trustObservation is required" }
            val isPairingOnly = observation.expectedPeer == ExpectedPeer.Unverified
            require(!isPairingOnly || intent is ConnectionIntent.Control) { "an unverified peer may only be paired" }
            val carriesToken = (intent as? ConnectionIntent.Control)?.pairingToken != null
            require(!isPairingOnly || !carriesToken) { "a pairing token needs the fingerprint of its code" }
            return ConnectionInitiator(
                attempt = requireNotNull(attempt) { "attempt is required" },
                connectionIntent = intent,
                trustObservation = observation,
                localDeviceHello = Preamble.requireHighestVersion(localDeviceHello),
                encodeIntent = encodeIntent,
            )
        }
    }

    companion object {
        fun builder() = Builder()
    }
}
