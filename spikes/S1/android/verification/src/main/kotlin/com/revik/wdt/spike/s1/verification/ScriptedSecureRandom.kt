package com.revik.wdt.spike.s1.verification

import java.security.SecureRandom

class ScriptedSecureRandom(private val scriptedBytes: ByteArray) : SecureRandom() {
    private var position = 0

    override fun nextBytes(bytes: ByteArray) {
        if (position + bytes.size > scriptedBytes.size) {
            throw VerificationException("the scripted random source is exhausted")
        }
        scriptedBytes.copyInto(bytes, 0, position, position + bytes.size)
        position += bytes.size
    }
}
