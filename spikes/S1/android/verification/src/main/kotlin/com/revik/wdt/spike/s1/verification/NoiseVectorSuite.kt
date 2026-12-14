package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.noise.HandshakeRole
import com.revik.wdt.spike.s1.noise.HandshakeState
import com.revik.wdt.spike.s1.noise.HexCodec
import com.revik.wdt.spike.s1.noise.NoiseConstants
import com.revik.wdt.spike.s1.noise.NoiseKeyPair
import com.revik.wdt.spike.s1.noise.NoiseTransport
import java.util.Properties

object NoiseVectorSuite {
    val RESOURCE_NAMES = listOf("noise-xx-cacophony.properties", "noise-xx-noise-c.properties")
    private const val HANDSHAKE_MESSAGE_COUNT = 3

    fun run(resourceName: String): String {
        val vector = VectorResource.load(resourceName)
        val protocolName = VectorResource.require(vector, "protocol_name")
        if (protocolName != NoiseConstants.PROTOCOL_NAME) {
            throw VerificationException("$resourceName holds $protocolName")
        }
        val initiator = newHandshake(vector, HandshakeRole.INITIATOR, "init")
        val responder = newHandshake(vector, HandshakeRole.RESPONDER, "resp")
        val messageCount = VectorResource.require(vector, "message.count").toInt()
        var initiatorTransport: NoiseTransport? = null
        var responderTransport: NoiseTransport? = null
        for (messageIndex in 0 until messageCount) {
            val payload = HexCodec.decode(VectorResource.require(vector, "message.$messageIndex.payload"))
            val expectedCiphertext = VectorResource.require(vector, "message.$messageIndex.ciphertext")
            val isInitiatorTurn = messageIndex % 2 == 0
            val writer = if (isInitiatorTurn) initiator else responder
            val reader = if (isInitiatorTurn) responder else initiator
            val ciphertext: ByteArray
            val decrypted: ByteArray
            if (messageIndex < HANDSHAKE_MESSAGE_COUNT) {
                ciphertext = writer.writeMessage(payload)
                decrypted = reader.readMessage(ciphertext)
            } else {
                val sendingTransport = checkNotNull(if (isInitiatorTurn) initiatorTransport else responderTransport)
                val receivingTransport = checkNotNull(if (isInitiatorTurn) responderTransport else initiatorTransport)
                ciphertext = sendingTransport.encrypt(payload)
                decrypted = receivingTransport.decrypt(ciphertext)
            }
            expectEqual("$resourceName ciphertext $messageIndex", expectedCiphertext, HexCodec.encode(ciphertext))
            expectEqual("$resourceName payload $messageIndex", HexCodec.encode(payload), HexCodec.encode(decrypted))
            if (messageIndex == HANDSHAKE_MESSAGE_COUNT - 1) {
                initiatorTransport = initiator.split()
                responderTransport = responder.split()
            }
        }
        val expectedHandshakeHash = vector.getProperty("handshake_hash")
        if (expectedHandshakeHash != null) {
            expectEqual("$resourceName initiator handshake hash", expectedHandshakeHash, HexCodec.encode(initiator.handshakeHash))
            expectEqual("$resourceName responder handshake hash", expectedHandshakeHash, HexCodec.encode(responder.handshakeHash))
        }
        return "$resourceName: $messageCount messages match"
    }

    private fun newHandshake(vector: Properties, role: HandshakeRole, prefix: String): HandshakeState {
        val ephemeralPrivateKey = HexCodec.decode(VectorResource.require(vector, "${prefix}_ephemeral"))
        return HandshakeState.builder()
            .role(role)
            .prologue(HexCodec.decode(VectorResource.require(vector, "${prefix}_prologue")))
            .localStaticKeyPair(NoiseKeyPair.fromPrivateKey(HexCodec.decode(VectorResource.require(vector, "${prefix}_static"))))
            .secureRandom(ScriptedSecureRandom(ephemeralPrivateKey))
            .build()
    }

    private fun expectEqual(label: String, expected: String, actual: String) {
        if (expected != actual) {
            throw VerificationException("$label differs: expected $expected but got $actual")
        }
    }
}
