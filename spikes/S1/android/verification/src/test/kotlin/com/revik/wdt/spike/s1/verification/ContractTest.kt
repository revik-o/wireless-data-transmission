package com.revik.wdt.spike.s1.verification

import com.revik.wdt.spike.s1.contract.ContractInitiator
import com.revik.wdt.spike.s1.contract.ContractOutcome
import com.revik.wdt.spike.s1.contract.ContractResponder
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.TimeUnit
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class ContractTest {
    @Test
    fun `Kotlin initiator and Kotlin responder complete the contract with equal handshake hashes`() {
        val executor = Executors.newSingleThreadExecutor()
        try {
            ServerSocket(0, 1, InetAddress.getLoopbackAddress()).use { serverSocket ->
                val responderOutcome: Future<ContractOutcome> =
                    executor.submit(Callable { ContractResponder().acceptAndRun(serverSocket) })

                val initiatorOutcome =
                    ContractInitiator().connectAndRun(InetSocketAddress(InetAddress.getLoopbackAddress(), serverSocket.localPort))

                val responderResult = responderOutcome.get(TIMEOUT_SECONDS, TimeUnit.SECONDS)
                assertEquals(initiatorOutcome.handshakeHashHexadecimal, responderResult.handshakeHashHexadecimal)
                assertEquals(HASH_HEXADECIMAL_LENGTH, initiatorOutcome.handshakeHashHexadecimal.length)
                assertTrue(initiatorOutcome.handshakeHashHexadecimal.all { character -> character in "0123456789abcdef" })
            }
        } finally {
            executor.shutdownNow()
        }
    }

    private companion object {
        const val TIMEOUT_SECONDS = 60L
        const val HASH_HEXADECIMAL_LENGTH = 64
    }
}
