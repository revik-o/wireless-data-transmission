package com.revik.wdt.spike.s1.contract

import com.revik.wdt.spike.s1.noise.HexCodec
import java.net.ServerSocket
import java.net.Socket
import java.security.MessageDigest
import java.security.SecureRandom

class ContractResponder(private val secureRandom: SecureRandom = SecureRandom()) {
    fun acceptAndRun(serverSocket: ServerSocket): ContractOutcome {
        serverSocket.soTimeout = SpikeContract.SOCKET_READ_TIMEOUT_MILLISECONDS
        val socket = serverSocket.accept()
        try {
            return run(socket)
        } finally {
            socket.close()
        }
    }

    fun run(socket: Socket): ContractOutcome {
        socket.soTimeout = SpikeContract.SOCKET_READ_TIMEOUT_MILLISECONDS
        socket.tcpNoDelay = true
        val channel = FramedChannel(socket.getInputStream(), socket.getOutputStream())
        val session = NoiseHandshakeDriver(secureRandom).respond(channel)
        if (!session.receive().contentEquals(SpikeContract.PING_MESSAGE)) {
            throw ContractException("expected ping")
        }
        session.send(SpikeContract.PONG_MESSAGE)
        val receivedDigest = MessageDigest.getInstance("SHA-256")
        var receivedMessageCount = 0
        while (true) {
            val message = session.receive()
            if (message.contentEquals(SpikeContract.DONE_MESSAGE)) {
                break
            }
            if (message.size != SpikeContract.BULK_MESSAGE_BYTES) {
                throw ContractException("bulk message $receivedMessageCount has ${message.size} bytes")
            }
            receivedDigest.update(message)
            receivedMessageCount += 1
        }
        if (receivedMessageCount != SpikeContract.BULK_MESSAGE_COUNT) {
            throw ContractException("received $receivedMessageCount bulk messages")
        }
        session.send(receivedDigest.digest())
        return ContractOutcome(HexCodec.encode(session.handshakeHash))
    }
}
