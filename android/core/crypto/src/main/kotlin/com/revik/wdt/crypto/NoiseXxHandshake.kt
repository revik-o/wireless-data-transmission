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
    private val replacedLengths: IntRange?,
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
    ): ByteArray =
        advance(message) {
            requireLength(payload.size, replacedLengths ?: message.payloadLengthBytes)
            val tokenBytes = message.tokens.fold(ByteArray(0)) { written, token -> written + writeToken(token) }
            tokenBytes + symmetricState.encryptAndHash(payload)
        }

    fun read(
        message: HandshakeMessage,
        received: ByteArray,
        outcomeOf: (ByteArray) -> ByteArray = { payload -> payload },
    ): ByteArray =
        advance(message) {
            requireLength(received.size, replacedLengths ?: message.lengthBytes)
            val reader = HandshakeMessageReader(received)
            message.tokens.forEach { token -> readToken(token, reader) }
            outcomeOf(symmetricState.decryptAndHash(reader.takeRemaining()))
        }

    @Synchronized
    fun split(): HandshakeResult =
        closingOnFailure {
            val remoteKey = remoteStaticKey
            val isComplete = completedMessageCount == HandshakeMessage.entries.size
            if (!isComplete || remoteKey == null) throw CryptoException(CryptoFailure.HANDSHAKE_OUT_OF_ORDER)
            val splitKeys = symmetricState.split()
            val result =
                wipedOnFailure(splitKeys::wipe) {
                    HandshakeResult
                        .builder()
                        .role(role)
                        .transportKeys(splitKeys.transportKeysFor(role))
                        .handshakeHash(symmetricState.handshakeHash)
                        .remoteStaticPublicKey(remoteKey)
                        .build()
                }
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
        private var suppliedEphemeralKeyPairSource: () -> X25519KeyPair = { X25519KeyPair.generate() }
        private var suppliedDiffieHellman: DiffieHellman = CheckedX25519()
        private var suppliedLengths: IntRange? = null

        fun role(role: NoiseRole) = apply { this.role = role }

        fun staticKeyPair(staticKeyPair: X25519KeyPair) = apply { this.staticKeyPair = staticKeyPair }

        fun prologue(prologue: ByteArray) = apply { this.prologue = prologue }

        fun ephemeralKeyPairSource(source: () -> X25519KeyPair) = apply { suppliedEphemeralKeyPairSource = source }

        fun diffieHellman(diffieHellman: DiffieHellman) = apply { suppliedDiffieHellman = diffieHellman }

        fun replacedLengths(lengths: IntRange) = apply { suppliedLengths = lengths }

        fun build() =
            NoiseXxHandshake(
                role = requireNotNull(role) { "role is required" },
                staticKeyPair = requireNotNull(staticKeyPair) { "staticKeyPair is required" },
                prologue = requireNotNull(prologue) { "prologue is required" },
                ephemeralKeyPairSource = suppliedEphemeralKeyPairSource,
                diffieHellman = suppliedDiffieHellman,
                replacedLengths = suppliedLengths,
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
