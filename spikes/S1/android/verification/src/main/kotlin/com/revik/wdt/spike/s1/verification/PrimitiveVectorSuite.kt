package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.noise.HexCodec
import com.revik.wdt.spike.s1.noise.NoiseException
import com.revik.wdt.spike.s1.noise.NoiseHashFunctions
import com.revik.wdt.spike.s1.noise.X25519KeyAgreement
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import org.bouncycastle.crypto.params.AEADParameters
import org.bouncycastle.crypto.params.KeyParameter

object PrimitiveVectorSuite {
    fun runAll(): List<String> =
        listOf(
            runSha256(),
            runHmacSha256(),
            runX25519(),
            runChaCha20Poly1305(),
            runX25519RejectsLowOrderPoint(),
        )

    private fun runSha256(): String {
        val digest = HexCodec.encode(NoiseHashFunctions.hash("abc".toByteArray(Charsets.US_ASCII)))
        expectEqual("SHA-256 abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", digest)
        return "SHA-256 FIPS 180 vector matches"
    }

    private fun runHmacSha256(): String {
        val key = ByteArray(20) { 0x0b }
        val mac = HexCodec.encode(NoiseHashFunctions.hmac(key, "Hi There".toByteArray(Charsets.US_ASCII)))
        expectEqual("HMAC-SHA-256 RFC 4231 case 1", "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7", mac)
        return "HMAC-SHA-256 RFC 4231 case 1 matches"
    }

    private fun runX25519(): String {
        val scalar = HexCodec.decode("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4")
        val coordinate = HexCodec.decode("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")
        val output = HexCodec.encode(X25519KeyAgreement.calculate(scalar, coordinate))
        expectEqual("X25519 RFC 7748 5.2", "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552", output)
        return "X25519 RFC 7748 section 5.2 matches"
    }

    private fun runX25519RejectsLowOrderPoint(): String {
        val scalar = HexCodec.decode("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4")
        val lowOrderPoint = ByteArray(32)
        try {
            X25519KeyAgreement.calculate(scalar, lowOrderPoint)
        } catch (rejection: NoiseException) {
            return "X25519 rejects the all-zero public key (all-zero shared secret)"
        }
        throw VerificationException("X25519 accepted the all-zero public key")
    }

    private fun runChaCha20Poly1305(): String {
        val plaintext = "Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it."
        val associatedData = HexCodec.decode("50515253c0c1c2c3c4c5c6c7")
        val key = HexCodec.decode("808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f")
        val nonce = HexCodec.decode("070000004041424344454647")
        val expectedCiphertext =
            "d31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d63dbea45e8ca9671282fafb69da92728b" +
                "1a71de0a9e060b2905d6a5b67ecd3b3692ddbd7f2d778b8c9803aee328091b58fab324e4fad675945585808b4831d7bc" +
                "3ff4def08e4b7a9de576d26586cec64b6116"
        val expectedTag = "1ae10b594f09e26a7e902ecbd0600691"
        val cipher = ChaCha20Poly1305()
        cipher.init(true, AEADParameters(KeyParameter(key), 128, nonce, associatedData))
        val plaintextBytes = plaintext.toByteArray(Charsets.US_ASCII)
        val output = ByteArray(cipher.getOutputSize(plaintextBytes.size))
        val processedLength = cipher.processBytes(plaintextBytes, 0, plaintextBytes.size, output, 0)
        cipher.doFinal(output, processedLength)
        expectEqual("ChaCha20-Poly1305 RFC 8439 2.8.2", expectedCiphertext + expectedTag, HexCodec.encode(output))
        return "ChaCha20-Poly1305 RFC 8439 section 2.8.2 matches"
    }

    private fun expectEqual(label: String, expected: String, actual: String) {
        if (expected != actual) {
            throw VerificationException("$label differs: expected $expected but got $actual")
        }
    }
}
