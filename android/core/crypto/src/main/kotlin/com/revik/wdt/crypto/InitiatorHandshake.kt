package com.revik.wdt.crypto

import com.revik.wdt.protocol.identity.DeviceFingerprint

class InitiatorHandshake internal constructor(
    override val exchange: NoiseXxHandshake,
) : NoiseHandshake() {
    fun writeFirstMessage(): ByteArray = exchange.write(HandshakeMessage.FIRST, ByteArray(0))

    fun readSecondMessage(message: ByteArray): DeviceFingerprint =
        synchronized(exchange) {
            exchange.read(HandshakeMessage.SECOND, message)
            PublicKeyFingerprint.of(requireNotNull(exchange.remoteStaticPublicKey()))
        }

    fun writeThirdMessage(connectionIntentPayload: ByteArray): ByteArray =
        exchange.write(HandshakeMessage.THIRD, connectionIntentPayload)

    companion object {
        fun start(
            staticKeyPair: StaticKeyPair,
            prologue: HandshakePrologue,
        ): InitiatorHandshake =
            InitiatorHandshake(NoiseXxHandshake.forProtocol(NoiseRole.INITIATOR, staticKeyPair, prologue))
    }
}
