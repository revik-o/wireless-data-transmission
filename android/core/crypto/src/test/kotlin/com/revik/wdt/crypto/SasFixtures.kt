package com.revik.wdt.crypto

import java.nio.ByteBuffer
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

internal val sessionHash = ByteArray(KEY_LENGTH_BYTES) { 0x11 }
internal val otherSessionHash = ByteArray(KEY_LENGTH_BYTES) { 0x22 }

internal fun nonceOf(value: Int) = ByteArray(KEY_LENGTH_BYTES) { value.toByte() }

internal class FixedRandom(
    private val value: ByteArray,
) : SecureRandom() {
    val drawn = mutableListOf<ByteArray>()
    var duringDraw: () -> Unit = {}

    override fun nextBytes(bytes: ByteArray) {
        value.copyInto(bytes)
        drawn.add(bytes)
        duringDraw()
    }
}

internal fun resultWith(
    role: NoiseRole,
    handshakeHash: ByteArray = sessionHash,
    transportKeys: TransportKeys = TransportKeys(ByteArray(KEY_LENGTH_BYTES), ByteArray(KEY_LENGTH_BYTES)),
): HandshakeResult =
    HandshakeResult
        .builder()
        .role(role)
        .handshakeHash(handshakeHash)
        .remoteStaticPublicKey(ByteArray(KEY_LENGTH_BYTES))
        .transportKeys(transportKeys)
        .build()

internal fun expectedCommitment(
    handshakeHash: ByteArray,
    responderNonce: ByteArray,
): ByteArray =
    MessageDigest
        .getInstance("SHA-256")
        .digest("WDT SAS commitment v1".encodeToByteArray() + handshakeHash + responderNonce)

internal fun expectedCode(
    handshakeHash: ByteArray,
    responderNonce: ByteArray,
    initiatorNonce: ByteArray,
): String {
    val pseudorandomKey = authenticate(ByteArray(KEY_LENGTH_BYTES), handshakeHash + responderNonce + initiatorNonce)
    val output = authenticate(pseudorandomKey, "WDT SAS v2".encodeToByteArray() + 1.toByte())
    val number =
        ByteBuffer
            .wrap(output)
            .int
            .toUInt()
            .toLong() % 1_000_000
    return number.toString().padStart(6, '0')
}

private fun authenticate(
    key: ByteArray,
    input: ByteArray,
): ByteArray {
    val authenticator = Mac.getInstance("HmacSHA256")
    authenticator.init(SecretKeySpec(key, "HmacSHA256"))
    return authenticator.doFinal(input)
}

internal fun exchangedCodes(
    initiatorResult: HandshakeResult,
    responderResult: HandshakeResult,
): Pair<String, String> {
    val responder = responderResult.startSasExchange() as SasResponder
    val initiator = initiatorResult.startSasExchange() as SasInitiator
    val awaitingReveal = initiator.acceptCommitment(responder.commitment)
    val opening = responder.reveal(awaitingReveal.initiatorNonce)
    return awaitingReveal.checkReveal(opening.responderNonce).digits to opening.code.digits
}
