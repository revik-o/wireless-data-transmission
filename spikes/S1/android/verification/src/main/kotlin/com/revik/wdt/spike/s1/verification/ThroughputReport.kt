package com.revik.wdt.spike.s1.verification

import java.util.Locale

class ThroughputReport(private val settings: ThroughputSettings = ThroughputSettings()) {
    fun generateLines(): List<String> {
        val chaCha = ChaChaPolyThroughput(settings).measure()
        val blake3 = Blake3Throughput(settings).measure()
        val handshakeTiming = HandshakeTiming(settings)
        val handshake = handshakeTiming.measureMedianMilliseconds()
        val staticKeyGeneration = handshakeTiming.measureStaticKeyGenerationMedianMilliseconds()
        return listOf(
            format("chacha20poly1305-encrypt-mib-per-second", chaCha.encryptMebibytesPerSecond),
            format("chacha20poly1305-decrypt-mib-per-second", chaCha.decryptMebibytesPerSecond),
            format("chacha20poly1305-encrypt-plus-decrypt-mib-per-second", chaCha.combinedMebibytesPerSecond),
            format("blake3-16-mib-per-second", blake3.mebibytesPerSecond),
            "blake3-16-digest ${blake3.digestHexadecimal}",
            format("handshake-median-milliseconds", handshake),
            format("static-key-generation-median-milliseconds", staticKeyGeneration),
        )
    }

    private fun format(label: String, value: Double): String = String.format(Locale.ROOT, "%s %.2f", label, value)
}
