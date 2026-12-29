package com.revik.wdt.crypto

import org.bouncycastle.crypto.modes.AEADCipher
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import org.bouncycastle.crypto.params.AEADParameters
import org.bouncycastle.crypto.params.KeyParameter

internal val transportKey = ByteArray(KEY_LENGTH_BYTES) { 0x42 }

internal fun patternOf(length: Int) = ByteArray(length) { index -> (index % 251 + 1).toByte() }

internal fun secretOf(key: ByteArray) = SecretBytes(key, CryptoFailure.CLOSED)

internal fun sendingCipher(
    counter: ULong = 0uL,
    key: ByteArray = transportKey.copyOf(),
    cipher: () -> AEADCipher = { ChaCha20Poly1305() },
) = SendingCipher(TransportCipherState(secretOf(key), counter), cipher)

internal fun receivingCipher(
    counter: ULong = 0uL,
    key: ByteArray = transportKey.copyOf(),
    cipher: () -> AEADCipher = { ChaCha20Poly1305() },
) = ReceivingCipher(TransportCipherState(secretOf(key), counter), cipher)

internal fun referenceCiphertext(
    plaintext: ByteArray,
    counter: ULong = 0uL,
): ByteArray {
    val cipher = ChaCha20Poly1305()
    cipher.init(true, AEADParameters(KeyParameter(transportKey), 128, chaChaPolyNonce(counter)))
    val ciphertext = ByteArray(cipher.getOutputSize(plaintext.size))
    cipher.doFinal(ciphertext, cipher.processBytes(plaintext, 0, plaintext.size, ciphertext, 0))
    return ciphertext
}

internal fun ByteArray.withoutLengthPrefix(): ByteArray = copyOfRange(2, size)

internal fun ReceivingCipher.decrypted(ciphertext: ByteArray): ByteArray {
    val frame = ciphertext.copyOf()
    return frame.copyOf(decryptInPlace(frame, 0, frame.size))
}

internal class HookedCipher(
    private val delegate: AEADCipher = ChaCha20Poly1305(),
    private val beforePiece: (Int) -> Unit = {},
    private val beforeTag: () -> Unit = {},
) : AEADCipher by delegate {
    override fun processBytes(
        input: ByteArray,
        inputOffset: Int,
        length: Int,
        output: ByteArray,
        outputOffset: Int,
    ): Int {
        beforePiece(length)
        return delegate.processBytes(input, inputOffset, length, output, outputOffset)
    }

    override fun doFinal(
        output: ByteArray,
        outputOffset: Int,
    ): Int {
        beforeTag()
        return delegate.doFinal(output, outputOffset)
    }
}
