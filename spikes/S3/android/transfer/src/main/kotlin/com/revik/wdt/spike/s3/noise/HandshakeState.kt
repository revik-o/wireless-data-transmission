package com.revik.wdt.spike.s3.noise

import java.io.ByteArrayOutputStream
import java.security.SecureRandom

class HandshakeState private constructor(
    private val role: HandshakeRole,
    prologue: ByteArray,
    private val localStaticKeyPair: NoiseKeyPair,
    private val secureRandom: SecureRandom,
) {
    private val symmetricState = SymmetricState(NoiseConstants.PROTOCOL_NAME)
    private var localEphemeralKeyPair: NoiseKeyPair? = null
    private var remoteEphemeralPublicKey: ByteArray? = null
    private var completedMessageCount = 0
    private var hasFailed = false

    var remoteStaticPublicKey: ByteArray? = null
        private set

    init {
        symmetricState.mixHash(prologue)
    }

    val isFinished: Boolean
        get() = completedMessageCount == MESSAGE_PATTERNS.size

    val handshakeHash: ByteArray
        get() = symmetricState.handshakeHash

    fun writeMessage(payload: ByteArray): ByteArray {
        requireOwnTurn(shouldWrite = true)
        return endSessionOnFailure {
            val output = ByteArrayOutputStream()
            MESSAGE_PATTERNS[completedMessageCount].forEach { token -> writeToken(token, output) }
            output.write(symmetricState.encryptAndHash(payload))
            completedMessageCount += 1
            checkedLength(output.toByteArray())
        }
    }

    fun readMessage(message: ByteArray): ByteArray {
        requireOwnTurn(shouldWrite = false)
        return endSessionOnFailure {
            checkedLength(message)
            val cursor = MessageCursor(message)
            MESSAGE_PATTERNS[completedMessageCount].forEach { token -> readToken(token, cursor) }
            val payload = symmetricState.decryptAndHash(cursor.takeRemaining())
            completedMessageCount += 1
            payload
        }
    }

    fun split(): NoiseTransport {
        check(isFinished) { "the handshake is not finished" }
        val (firstCipherState, secondCipherState) = symmetricState.split()
        return when (role) {
            HandshakeRole.INITIATOR -> NoiseTransport(firstCipherState, secondCipherState, handshakeHash)
            HandshakeRole.RESPONDER -> NoiseTransport(secondCipherState, firstCipherState, handshakeHash)
        }
    }

    private fun <Result> endSessionOnFailure(operation: () -> Result): Result {
        try {
            return operation()
        } catch (failure: NoiseException) {
            hasFailed = true
            throw failure
        }
    }

    private fun requireOwnTurn(shouldWrite: Boolean) {
        check(!hasFailed) { "the handshake failed and the session is over" }
        check(!isFinished) { "the handshake is finished" }
        val initiatorWrites = completedMessageCount % 2 == 0
        val isOwnWrite = (role == HandshakeRole.INITIATOR) == initiatorWrites
        check(isOwnWrite == shouldWrite) { "it is not this side's turn" }
    }

    private fun checkedLength(message: ByteArray): ByteArray {
        if (message.size > NoiseConstants.MAXIMUM_MESSAGE_LENGTH_BYTES) {
            throw NoiseException("a Noise message is at most ${NoiseConstants.MAXIMUM_MESSAGE_LENGTH_BYTES} bytes")
        }
        return message
    }

    private fun writeToken(token: HandshakeToken, output: ByteArrayOutputStream) {
        when (token) {
            HandshakeToken.EPHEMERAL -> {
                val ephemeralKeyPair = NoiseKeyPair.generate(secureRandom)
                localEphemeralKeyPair = ephemeralKeyPair
                output.write(ephemeralKeyPair.publicKey)
                symmetricState.mixHash(ephemeralKeyPair.publicKey)
            }
            HandshakeToken.STATIC -> output.write(symmetricState.encryptAndHash(localStaticKeyPair.publicKey))
            else -> mixDiffieHellman(token)
        }
    }

    private fun readToken(token: HandshakeToken, cursor: MessageCursor) {
        when (token) {
            HandshakeToken.EPHEMERAL -> {
                val publicKey = cursor.take(NoiseConstants.KEY_LENGTH_BYTES)
                remoteEphemeralPublicKey = publicKey
                symmetricState.mixHash(publicKey)
            }
            HandshakeToken.STATIC -> {
                val encryptedLength =
                    if (symmetricState.hasKey) {
                        NoiseConstants.KEY_LENGTH_BYTES + NoiseConstants.TAG_LENGTH_BYTES
                    } else {
                        NoiseConstants.KEY_LENGTH_BYTES
                    }
                remoteStaticPublicKey = symmetricState.decryptAndHash(cursor.take(encryptedLength))
            }
            else -> mixDiffieHellman(token)
        }
    }

    private fun mixDiffieHellman(token: HandshakeToken) {
        val isInitiator = role == HandshakeRole.INITIATOR
        val (localPrivateKey, remotePublicKey) =
            when (token) {
                HandshakeToken.EPHEMERAL_EPHEMERAL -> Pair(requireLocalEphemeral().privateKey, requireRemoteEphemeral())
                HandshakeToken.EPHEMERAL_STATIC ->
                    if (isInitiator) {
                        Pair(requireLocalEphemeral().privateKey, requireRemoteStatic())
                    } else {
                        Pair(localStaticKeyPair.privateKey, requireRemoteEphemeral())
                    }
                HandshakeToken.STATIC_EPHEMERAL ->
                    if (isInitiator) {
                        Pair(localStaticKeyPair.privateKey, requireRemoteEphemeral())
                    } else {
                        Pair(requireLocalEphemeral().privateKey, requireRemoteStatic())
                    }
                else -> throw IllegalStateException("not a Diffie-Hellman token: $token")
            }
        symmetricState.mixKey(X25519KeyAgreement.calculate(localPrivateKey, remotePublicKey))
    }

    private fun requireLocalEphemeral(): NoiseKeyPair = checkNotNull(localEphemeralKeyPair) { "no local ephemeral key" }

    private fun requireRemoteEphemeral(): ByteArray = checkNotNull(remoteEphemeralPublicKey) { "no remote ephemeral key" }

    private fun requireRemoteStatic(): ByteArray = checkNotNull(remoteStaticPublicKey) { "no remote static key" }

    private class MessageCursor(private val message: ByteArray) {
        private var position = 0

        fun take(length: Int): ByteArray {
            if (message.size - position < length) {
                throw NoiseException("the Noise message is too short")
            }
            val taken = message.copyOfRange(position, position + length)
            position += length
            return taken
        }

        fun takeRemaining(): ByteArray = take(message.size - position)
    }

    class Builder {
        private var role: HandshakeRole? = null
        private var prologue = ByteArray(0)
        private var localStaticKeyPair: NoiseKeyPair? = null
        private var secureRandom = SecureRandom()

        fun role(role: HandshakeRole) = apply { this.role = role }

        fun prologue(prologue: ByteArray) = apply { this.prologue = prologue }

        fun localStaticKeyPair(localStaticKeyPair: NoiseKeyPair) = apply { this.localStaticKeyPair = localStaticKeyPair }

        fun secureRandom(secureRandom: SecureRandom) = apply { this.secureRandom = secureRandom }

        fun build(): HandshakeState =
            HandshakeState(
                role = requireNotNull(role) { "role is required" },
                prologue = prologue,
                localStaticKeyPair = requireNotNull(localStaticKeyPair) { "localStaticKeyPair is required" },
                secureRandom = secureRandom,
            )
    }

    companion object {
        private val MESSAGE_PATTERNS =
            listOf(
                listOf(HandshakeToken.EPHEMERAL),
                listOf(
                    HandshakeToken.EPHEMERAL,
                    HandshakeToken.EPHEMERAL_EPHEMERAL,
                    HandshakeToken.STATIC,
                    HandshakeToken.EPHEMERAL_STATIC,
                ),
                listOf(HandshakeToken.STATIC, HandshakeToken.STATIC_EPHEMERAL),
            )

        fun builder() = Builder()
    }
}
