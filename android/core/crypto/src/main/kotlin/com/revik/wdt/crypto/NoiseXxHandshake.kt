package com.revik.wdt.crypto

import java.io.Closeable

private const val ENCRYPTED_KEY_LENGTH_BYTES = 48

private fun requireLength(
    length: Int,
    allowedLengths: IntRange,
) {
    if (length !in allowedLengths) throw CryptoException(CryptoFailure.HANDSHAKE_MESSAGE_LENGTH)
}

internal class NoiseXxHandshake private constructor(
    private val role: NoiseRole,
    private val staticKeyPair: X25519KeyPair,
    prologue: ByteArray,
    private val ephemeralKeyPairSource: () -> X25519KeyPair,
    private val diffieHellman: DiffieHellman,
) : Closeable {
    val symmetricState = NoiseSymmetricState(prologue)
    private var ephemeralKeyPair: X25519KeyPair? = null
    private var remoteEphemeralKey: ByteArray? = null
    private var remoteStaticKey: ByteArray? = null
    private var completedMessageCount = 0
    private var isClosed = false

    val nextMessage: HandshakeMessage?
        @Synchronized
        get() = if (isClosed) null else HandshakeMessage.entries.getOrNull(completedMessageCount)

    @Synchronized
    fun remoteStaticPublicKey(): ByteArray? = remoteStaticKey?.copyOf()

    fun write(
        message: HandshakeMessage,
        payload: ByteArray,
        allowedPayloadLengths: IntRange = message.payloadLengthBytes,
    ): ByteArray =
        advance(message) {
            requireLength(payload.size, allowedPayloadLengths)
            val tokenBytes = message.tokens.fold(ByteArray(0)) { written, token -> written + writeToken(token) }
            tokenBytes + symmetricState.encryptAndHash(payload)
        }

    fun read(
        message: HandshakeMessage,
        received: ByteArray,
        allowedMessageLengths: IntRange = message.lengthBytes,
    ): ByteArray =
        advance(message) {
            requireLength(received.size, allowedMessageLengths)
            val reader = HandshakeMessageReader(received)
            message.tokens.forEach { token -> readToken(token, reader) }
            symmetricState.decryptAndHash(reader.takeRemaining())
        }

    @Synchronized
    fun split(): HandshakeResult =
        closingOnFailure {
            val remoteKey = remoteStaticKey
            val isComplete = completedMessageCount == HandshakeMessage.entries.size
            if (!isComplete || remoteKey == null) throw CryptoException(CryptoFailure.HANDSHAKE_OUT_OF_ORDER)
            val splitKeys = symmetricState.split()
            val isInitiator = role == NoiseRole.INITIATOR
            val result =
                HandshakeResult
                    .builder()
                    .role(role)
                    .transportKeys(
                        TransportKeys(
                            sendKey = if (isInitiator) splitKeys.first else splitKeys.second,
                            receiveKey = if (isInitiator) splitKeys.second else splitKeys.first,
                        ),
                    ).handshakeHash(symmetricState.handshakeHash)
                    .remoteStaticPublicKey(remoteKey)
                    .build()
            close()
            result
        }

    @Synchronized
    override fun close() {
        isClosed = true
        symmetricState.close()
        ephemeralKeyPair?.close()
        ephemeralKeyPair = null
        remoteEphemeralKey = null
        remoteStaticKey = null
    }

    @Synchronized
    private fun advance(
        message: HandshakeMessage,
        step: () -> ByteArray,
    ): ByteArray =
        closingOnFailure {
            if (nextMessage != message) throw CryptoException(CryptoFailure.HANDSHAKE_OUT_OF_ORDER)
            val output = step()
            completedMessageCount++
            output
        }

    private fun <R> closingOnFailure(action: () -> R): R {
        var hasSucceeded = false
        try {
            val outcome = action()
            hasSucceeded = true
            return outcome
        } finally {
            if (!hasSucceeded) close()
        }
    }

    private fun writeToken(token: HandshakeToken): ByteArray =
        when (token) {
            HandshakeToken.EPHEMERAL -> {
                writeEphemeralKey()
            }

            HandshakeToken.STATIC -> {
                symmetricState.encryptAndHash(staticKeyPair.publicKey)
            }

            else -> {
                mixSharedSecret(token)
                ByteArray(0)
            }
        }

    private fun writeEphemeralKey(): ByteArray {
        val keyPair = ephemeralKeyPairSource()
        ephemeralKeyPair = keyPair
        symmetricState.mixHash(keyPair.publicKey)
        return keyPair.publicKey.copyOf()
    }

    private fun readToken(
        token: HandshakeToken,
        reader: HandshakeMessageReader,
    ) {
        when (token) {
            HandshakeToken.EPHEMERAL -> {
                val remoteKey = reader.take(KEY_LENGTH_BYTES)
                remoteEphemeralKey = remoteKey
                symmetricState.mixHash(remoteKey)
            }

            HandshakeToken.STATIC -> {
                remoteStaticKey = symmetricState.decryptAndHash(reader.take(ENCRYPTED_KEY_LENGTH_BYTES))
            }

            else -> {
                mixSharedSecret(token)
            }
        }
    }

    private fun mixSharedSecret(token: HandshakeToken) {
        val isInitiator = role == NoiseRole.INITIATOR
        val usesLocalEphemeralKey =
            token == HandshakeToken.EPHEMERAL_EPHEMERAL ||
                (token == HandshakeToken.EPHEMERAL_STATIC) == isInitiator
        val usesRemoteEphemeralKey =
            token == HandshakeToken.EPHEMERAL_EPHEMERAL ||
                (token == HandshakeToken.STATIC_EPHEMERAL) == isInitiator
        val localKeyPair = if (usesLocalEphemeralKey) ephemeralKeyPair else staticKeyPair
        val remoteKey = if (usesRemoteEphemeralKey) remoteEphemeralKey else remoteStaticKey
        val sharedSecret = diffieHellman.sharedSecret(requireNotNull(localKeyPair), requireNotNull(remoteKey))
        try {
            symmetricState.mixKey(sharedSecret)
        } finally {
            sharedSecret.fill(0)
        }
    }

    class Builder {
        private var role: NoiseRole? = null
        private var staticKeyPair: X25519KeyPair? = null
        private var prologue: ByteArray? = null
        private var ephemeralKeyPairSource: () -> X25519KeyPair = { X25519KeyPair.generate() }
        private var diffieHellman: DiffieHellman = CheckedX25519()

        fun role(role: NoiseRole) = apply { this.role = role }

        fun staticKeyPair(staticKeyPair: X25519KeyPair) = apply { this.staticKeyPair = staticKeyPair }

        fun prologue(prologue: ByteArray) = apply { this.prologue = prologue }

        fun ephemeralKeyPairSource(source: () -> X25519KeyPair) = apply { this.ephemeralKeyPairSource = source }

        fun diffieHellman(diffieHellman: DiffieHellman) = apply { this.diffieHellman = diffieHellman }

        fun build() =
            NoiseXxHandshake(
                role = requireNotNull(role) { "role is required" },
                staticKeyPair = requireNotNull(staticKeyPair) { "staticKeyPair is required" },
                prologue = requireNotNull(prologue) { "prologue is required" },
                ephemeralKeyPairSource = ephemeralKeyPairSource,
                diffieHellman = diffieHellman,
            )
    }

    companion object {
        fun builder() = Builder()

        fun forProtocol(
            role: NoiseRole,
            staticKeyPair: StaticKeyPair,
            prologue: HandshakePrologue,
        ): NoiseXxHandshake =
            builder()
                .role(role)
                .staticKeyPair(staticKeyPair.keyPair)
                .prologue(prologue.bytes)
                .build()
    }
}
