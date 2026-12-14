package com.revik.wdt.spike.s1.contract

import com.revik.wdt.spike.s1.noise.NoiseTransport

class SecureSession(private val channel: FramedChannel, private val transport: NoiseTransport) {
    val handshakeHash: ByteArray
        get() = transport.handshakeHash

    fun send(plaintext: ByteArray) {
        channel.writeFrame(transport.encrypt(plaintext))
    }

    fun receive(): ByteArray = transport.decrypt(channel.readFrame())
}
