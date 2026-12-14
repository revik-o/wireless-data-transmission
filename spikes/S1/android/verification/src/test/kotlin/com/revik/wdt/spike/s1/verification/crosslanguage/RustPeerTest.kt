package com.revik.wdt.spike.s1.verification.crosslanguage

import com.revik.wdt.spike.s1.contract.ContractInitiator
import com.revik.wdt.spike.s1.contract.ContractOutcome
import com.revik.wdt.spike.s1.contract.ContractResponder
import java.io.BufferedReader
import java.io.File
import java.io.InputStreamReader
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

class RustPeerTest {
    private val peerBinary = File(checkNotNull(System.getProperty("s1.peer.binary")) { "s1.peer.binary is not set" })

    @Test
    fun `Kotlin initiator completes the contract against the Rust responder with equal handshake hashes`() {
        assertTrue(peerBinary.canExecute(), "missing $peerBinary")
        val process = ProcessBuilder(peerBinary.path, "respond", "--listen", "127.0.0.1:0").start()
        try {
            val listeningLine = BufferedReader(InputStreamReader(process.errorStream)).readLine()
            assertTrue(listeningLine.startsWith("listening "), "unexpected first line: $listeningLine")
            val address = listeningLine.removePrefix("listening ").trim()

            val outcome =
                ContractInitiator().connectAndRun(
                    InetSocketAddress(address.substringBeforeLast(':'), address.substringAfterLast(':').toInt()),
                )

            val peerLines = awaitSuccessfulPeerLines(process)
            assertEquals("handshake-hash ${outcome.handshakeHashHexadecimal}", peerLines[0])
            assertEquals("ok", peerLines[1])
        } finally {
            process.destroyForcibly()
        }
    }

    @Test
    fun `Rust initiator completes the contract against the Kotlin responder with equal handshake hashes`() {
        assertTrue(peerBinary.canExecute(), "missing $peerBinary")
        val executor = Executors.newSingleThreadExecutor()
        try {
            ServerSocket(0, 1, InetAddress.getLoopbackAddress()).use { serverSocket ->
                val responderOutcome: Future<ContractOutcome> =
                    executor.submit(Callable { ContractResponder().acceptAndRun(serverSocket) })
                val process =
                    ProcessBuilder(peerBinary.path, "initiate", "--connect", "127.0.0.1:${serverSocket.localPort}").start()
                try {
                    val peerLines = awaitSuccessfulPeerLines(process)
                    val outcome = responderOutcome.get(TIMEOUT_SECONDS, TimeUnit.SECONDS)
                    assertEquals("handshake-hash ${outcome.handshakeHashHexadecimal}", peerLines[0])
                    assertEquals("ok", peerLines[1])
                } finally {
                    process.destroyForcibly()
                }
            }
        } finally {
            executor.shutdownNow()
        }
    }

    private fun awaitSuccessfulPeerLines(process: Process): List<String> {
        assertTrue(process.waitFor(TIMEOUT_SECONDS, TimeUnit.SECONDS), "peer did not exit")
        val lines = BufferedReader(InputStreamReader(process.inputStream)).readLines()
        assertEquals(0, process.exitValue(), "peer failed")
        assertEquals(EXPECTED_OUTPUT_LINES, lines.size, "peer output: $lines")
        return lines
    }

    private companion object {
        const val TIMEOUT_SECONDS = 60L
        const val EXPECTED_OUTPUT_LINES = 2
    }
}
