package com.revik.wdt.spike.s1.contract

import com.revik.wdt.spike.s1.noise.HexCodec
import java.net.InetSocketAddress
import java.net.Socket
import java.security.MessageDigest
import java.security.SecureRandom
import kotlin.random.Random

class ContractInitiator(private val secureRandom: SecureRandom = SecureRandom()) {
    fun connectAndRun(address: InetSocketAddress): ContractOutcome {
        val socket = Socket()
        try {
            socket.soTimeout = SpikeContract.SOCKET_READ_TIMEOUT_MILLISECONDS
            socket.tcpNoDelay = true
            socket.connect(address, SpikeContract.SOCKET_CONNECT_TIMEOUT_MILLISECONDS)
            return run(socket)
        } finally {
            socket.close()
        }
    }

    fun run(socket: Socket): ContractOutcome {
        socket.soTimeout = SpikeContract.SOCKET_READ_TIMEOUT_MILLISECONDS
        val channel = FramedChannel(socket.getInputStream(), socket.getOutputStream())
        val session = NoiseHandshakeDriver(secureRandom).initiate(channel)
        session.send(SpikeContract.PING_MESSAGE)
        expectMessage(session.receive(), SpikeContract.PONG_MESSAGE, "pong")
        val sentDigest = MessageDigest.getInstance("SHA-256")
        repeat(SpikeContract.BULK_MESSAGE_COUNT) { messageIndex ->
            val bulkMessage = Random.Default.nextBytes(SpikeContract.BULK_MESSAGE_BYTES)
            sentDigest.update(bulkMessage)
            session.send(bulkMessage)
        }
        session.send(SpikeContract.DONE_MESSAGE)
        val responderDigest = session.receive()
        if (responderDigest.size != SpikeContract.DIGEST_BYTES) {
            throw ContractException("the responder digest has ${responderDigest.size} bytes")
        }
        if (!MessageDigest.isEqual(responderDigest, sentDigest.digest())) {
            throw ContractException("the responder digest does not match the sent data")
        }
        return ContractOutcome(HexCodec.encode(session.handshakeHash))
    }

    private fun expectMessage(received: ByteArray, expected: ByteArray, expectedName: String) {
        if (!received.contentEquals(expected)) {
            throw ContractException("expected $expectedName but received ${received.size} bytes")
        }
    }
}
