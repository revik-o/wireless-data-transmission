package com.revik.wdt.spike.s3.device

import com.revik.wdt.spike.s3.wire.SpikeContract
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.util.Locale
import java.util.concurrent.TimeUnit
import kotlin.test.Test
import kotlin.test.assertEquals

class RawTcpTest {
    private val totalBytes = MeasurementReport.argument("totalMebibytes").toLong() * SpikeContract.BYTES_PER_MEBIBYTE

    @Test
    fun sendsRawBytesToHost() {
        Socket().use { socket ->
            socket.tcpNoDelay = true
            socket.connect(
                InetSocketAddress(MeasurementReport.argument("hostAddress"), MeasurementReport.argument("hostPort").toInt()),
                SpikeContract.CONNECT_TIMEOUT_MILLISECONDS,
            )
            val block = ByteArray(BLOCK_BYTES)
            val started = System.nanoTime()
            val output = socket.getOutputStream()
            var sent = 0L
            while (sent < totalBytes) {
                output.write(block)
                sent += block.size
            }
            output.flush()
            assertEquals(ACKNOWLEDGEMENT_BYTE, socket.getInputStream().read())
            record(started)
        }
    }

    @Test
    fun receivesRawBytesFromHost() {
        ServerSocket(MeasurementReport.argument("listenPort").toInt()).use { serverSocket ->
            MeasurementReport.record("listening", serverSocket.localPort.toString())
            serverSocket.accept().use { socket ->
                val started = System.nanoTime()
                val block = ByteArray(BLOCK_BYTES)
                val input = socket.getInputStream()
                var received = 0L
                while (received < totalBytes) {
                    val read = input.read(block)
                    check(read > 0) { "the host closed after $received bytes" }
                    received += read
                }
                socket.getOutputStream().write(ACKNOWLEDGEMENT_BYTE)
                socket.getOutputStream().flush()
                record(started)
            }
        }
    }

    private fun record(startedNanoseconds: Long) {
        val seconds = (System.nanoTime() - startedNanoseconds).toDouble() / TimeUnit.SECONDS.toNanos(1)
        MeasurementReport.record(
            "report",
            String.format(Locale.ROOT, "%.1f", totalBytes.toDouble() / SpikeContract.BYTES_PER_MEBIBYTE / seconds),
        )
    }

    private companion object {
        const val BLOCK_BYTES = 64 * 1024
        const val ACKNOWLEDGEMENT_BYTE = 1
    }
}
