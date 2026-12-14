package com.revik.wdt.spike.s1.peer

import com.revik.wdt.spike.s1.contract.ContractInitiator
import com.revik.wdt.spike.s1.contract.ContractOutcome
import com.revik.wdt.spike.s1.contract.ContractResponder
import java.net.InetSocketAddress
import java.net.ServerSocket
import kotlin.system.exitProcess

private const val LISTEN_OPTION = "--listen"
private const val CONNECT_OPTION = "--connect"
private const val RESPOND_COMMAND = "respond"
private const val INITIATE_COMMAND = "initiate"
private const val USAGE_EXIT_CODE = 2
private const val FAILURE_EXIT_CODE = 1

fun main(arguments: Array<String>) {
    if (arguments.size != 3) {
        usageFailure()
    }
    val address = parseAddress(arguments[2])
    val outcome =
        try {
            when {
                arguments[0] == RESPOND_COMMAND && arguments[1] == LISTEN_OPTION -> respond(address)
                arguments[0] == INITIATE_COMMAND && arguments[1] == CONNECT_OPTION -> ContractInitiator().connectAndRun(address)
                else -> usageFailure()
            }
        } catch (failure: Exception) {
            System.err.println("s1-kotlin-peer failed: $failure")
            exitProcess(FAILURE_EXIT_CODE)
        }
    println("handshake-hash ${outcome.handshakeHashHexadecimal}")
    println("ok")
}

private fun respond(address: InetSocketAddress): ContractOutcome {
    ServerSocket().use { serverSocket ->
        serverSocket.reuseAddress = true
        serverSocket.bind(address)
        System.err.println("listening ${serverSocket.inetAddress.hostAddress}:${serverSocket.localPort}")
        return ContractResponder().acceptAndRun(serverSocket)
    }
}

private fun parseAddress(text: String): InetSocketAddress {
    val separatorIndex = text.lastIndexOf(':')
    if (separatorIndex <= 0) {
        usageFailure()
    }
    return InetSocketAddress(text.substring(0, separatorIndex), text.substring(separatorIndex + 1).toInt())
}

private fun usageFailure(): Nothing {
    System.err.println("usage: s1-kotlin-peer respond --listen <address:port> | initiate --connect <address:port>")
    exitProcess(USAGE_EXIT_CODE)
}
