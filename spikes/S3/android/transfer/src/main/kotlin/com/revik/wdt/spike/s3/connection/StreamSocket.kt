package com.revik.wdt.spike.s3.connection

import com.revik.wdt.spike.s3.wire.SpikeContract
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket

object StreamSocket {
    fun connect(address: InetSocketAddress): Socket {
        val socket = Socket()
        try {
            configure(socket)
            socket.connect(address, SpikeContract.CONNECT_TIMEOUT_MILLISECONDS)
            return socket
        } catch (failure: Throwable) {
            socket.close()
            throw failure
        }
    }

    fun accept(serverSocket: ServerSocket, timeoutMilliseconds: Int): Socket {
        serverSocket.soTimeout = timeoutMilliseconds
        val socket = serverSocket.accept()
        configure(socket)
        return socket
    }

    fun parseAddress(text: String): InetSocketAddress {
        val separatorIndex = text.lastIndexOf(':')
        require(separatorIndex > 0) { "expected <address:port> but got $text" }
        return InetSocketAddress(text.substring(0, separatorIndex), text.substring(separatorIndex + 1).toInt())
    }

    private fun configure(socket: Socket) {
        socket.tcpNoDelay = true
        socket.soTimeout = SpikeContract.SOCKET_TIMEOUT_MILLISECONDS
    }
}
