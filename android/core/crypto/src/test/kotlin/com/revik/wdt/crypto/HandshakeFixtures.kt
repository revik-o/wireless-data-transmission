package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.vectors.NoiseVectorCase
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

internal val emptyPayload = ByteArray(0)
internal val controlPayload = """{"connectionPurpose":"control"}""".encodeToByteArray()

internal fun bytesOf(text: String): ByteArray = text.chunked(2).map { pair -> pair.toInt(16).toByte() }.toByteArray()

internal fun ByteArray.hex(): String = joinToString("") { byte -> "%02x".format(byte) }

internal fun JsonObject.bytes(name: String): ByteArray = bytesOf(requireString(name))

internal fun noiseCases(file: String): List<JsonObject> =
    NoiseVectorCase.load("noise/$file").cases.map { vectorCase -> vectorCase.fields }

internal fun ByteArray.isWiped(): Boolean = all { byte -> byte == 0.toByte() }

internal fun X25519KeyPair.privateKeyReference(): ByteArray = usingPrivateKey { privateKey -> privateKey }

internal fun TransportKeys.sendKeyReference(): ByteArray = usingSendKey { key -> key }

internal fun TransportKeys.receiveKeyReference(): ByteArray = usingReceiveKey { key -> key }

internal fun assertCryptoFailure(
    expected: CryptoFailure,
    action: () -> Any?,
) = assertEquals(expected, assertFailsWith<CryptoException> { action() }.failure)

internal fun Thread.isBlockedSoon(): Boolean {
    val deadline = System.nanoTime() + 5_000_000_000L
    while (state != Thread.State.BLOCKED && isAlive && System.nanoTime() < deadline) Thread.yield()
    return state == Thread.State.BLOCKED
}

internal class CountingDiffieHellman : DiffieHellman {
    var operationCount = 0
    var afterAgreement: () -> Unit = {}
    val sharedSecrets = mutableListOf<ByteArray>()

    override fun sharedSecret(
        keyPair: X25519KeyPair,
        remotePublicKey: ByteArray,
    ): ByteArray {
        operationCount++
        val sharedSecret = CheckedX25519().sharedSecret(keyPair, remotePublicKey)
        sharedSecrets.add(sharedSecret)
        afterAgreement()
        return sharedSecret
    }
}

internal class Side(
    role: NoiseRole,
    prologue: ByteArray = "prologue".encodeToByteArray(),
    staticPrivateKey: ByteArray? = null,
    ephemeralPrivateKey: ByteArray? = null,
) {
    val staticKeyPair =
        staticPrivateKey?.let { key -> StaticKeyPair.fromPrivateKey(key) } ?: StaticKeyPair.generate()
    val ephemeralKeyPair =
        ephemeralPrivateKey?.let { key -> X25519KeyPair.fromPrivateKey(key) } ?: X25519KeyPair.generate()
    val diffieHellman = CountingDiffieHellman()
    private var isEphemeralKeyTaken = false
    val exchange =
        NoiseXxHandshake
            .builder()
            .role(role)
            .staticKeyPair(staticKeyPair.keyPair)
            .prologue(prologue)
            .ephemeralKeyPairSource {
                isEphemeralKeyTaken = true
                ephemeralKeyPair
            }.diffieHellman(diffieHellman)
            .build()
    private val stateSecrets =
        listOf(
            exchange.symmetricState.chainingKey,
            exchange.symmetricState.handshakeHash,
            exchange.symmetricState.cipherState.key,
        )
    private val ephemeralSecret = ephemeralKeyPair.privateKeyReference()
    val secrets get() = if (isEphemeralKeyTaken) stateSecrets + ephemeralSecret else stateSecrets
    val handshake =
        if (role == NoiseRole.INITIATOR) InitiatorHandshake(exchange) else ResponderHandshake(exchange)

    fun perform(
        message: HandshakeMessage,
        input: ByteArray = emptyPayload,
    ): ByteArray =
        when (handshake) {
            is InitiatorHandshake -> {
                when (message) {
                    HandshakeMessage.FIRST -> handshake.writeFirstMessage()
                    HandshakeMessage.SECOND -> emptyPayload.also { handshake.readSecondMessage(input) }
                    HandshakeMessage.THIRD -> handshake.writeThirdMessage(input)
                }
            }

            is ResponderHandshake -> {
                when (message) {
                    HandshakeMessage.FIRST -> emptyPayload.also { handshake.readFirstMessage(input) }
                    HandshakeMessage.SECOND -> handshake.writeSecondMessage()
                    HandshakeMessage.THIRD -> handshake.readThirdMessage(input)
                }
            }

            else -> {
                error("unknown handshake")
            }
        }
}

internal class Exchange(
    val initiator: Side = Side(NoiseRole.INITIATOR),
    val responder: Side = Side(NoiseRole.RESPONDER),
) {
    val messages = mutableListOf<ByteArray>()
    var receivedPayload = emptyPayload

    fun run(
        messageCount: Int = 3,
        payload: ByteArray = controlPayload,
    ): Exchange {
        HandshakeMessage.entries.take(messageCount).forEach { message ->
            val isFromInitiator = message != HandshakeMessage.SECOND
            val sender = if (isFromInitiator) initiator else responder
            val receiver = if (isFromInitiator) responder else initiator
            val input = if (message == HandshakeMessage.THIRD) payload else emptyPayload
            messages.add(sender.perform(message, input))
            receivedPayload = receiver.perform(message, messages.last())
        }
        return this
    }
}
