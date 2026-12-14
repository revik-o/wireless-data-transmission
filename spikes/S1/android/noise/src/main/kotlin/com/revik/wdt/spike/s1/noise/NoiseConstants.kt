package com.revik.wdt.spike.s1.noise

object NoiseConstants {
    const val PROTOCOL_NAME = "Noise_XX_25519_ChaChaPoly_SHA256"
    const val HASH_LENGTH_BYTES = 32
    const val KEY_LENGTH_BYTES = 32
    const val TAG_LENGTH_BYTES = 16
    const val NONCE_LENGTH_BYTES = 12
    const val NONCE_COUNTER_OFFSET_BYTES = 4
    const val MAXIMUM_MESSAGE_LENGTH_BYTES = 65535
}
