package com.revik.wdt.crypto

class ResponderHandshake internal constructor(
    override val exchange: NoiseXxHandshake,
) : NoiseHandshake() {
    fun readFirstMessage(message: ByteArray) {
        exchange.read(HandshakeMessage.FIRST, message)
    }

    fun writeSecondMessage(): ByteArray = exchange.write(HandshakeMessage.SECOND, ByteArray(0))

    fun readThirdMessage(message: ByteArray): ByteArray = exchange.read(HandshakeMessage.THIRD, message)

    companion object {
        fun start(
            staticKeyPair: StaticKeyPair,
            prologue: HandshakePrologue,
        ): ResponderHandshake =
            ResponderHandshake(NoiseXxHandshake.forProtocol(NoiseRole.RESPONDER, staticKeyPair, prologue))
    }
}
