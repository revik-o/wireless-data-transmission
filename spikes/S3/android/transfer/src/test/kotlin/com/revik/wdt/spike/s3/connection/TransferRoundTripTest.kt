package com.revik.wdt.spike.s3.connection

import com.revik.wdt.spike.s3.session.SenderSettings
import com.revik.wdt.spike.s3.session.TransferReceiver
import com.revik.wdt.spike.s3.session.TransferSender
import com.revik.wdt.spike.s3.wire.ChunkHeader
import com.revik.wdt.spike.s3.wire.FlushMode
import com.revik.wdt.spike.s3.wire.PayloadPattern
import com.revik.wdt.spike.s3.wire.SessionHeader
import com.revik.wdt.spike.s3.wire.SpikeProtocolException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import java.io.EOFException
import java.io.File
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.nio.file.Files
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertIs

class TransferRoundTripTest {
    private fun transfer(totalBytes: Long, chunkBytes: Int, streamCount: Int, batchChunks: Long, flushMode: FlushMode): ByteArray {
        val outputFile = File.createTempFile("s3-round-trip", ".bin")
        try {
            ServerSocket(0, 16, InetAddress.getLoopbackAddress()).use { serverSocket ->
                runBlocking {
                    val receiver = async(Dispatchers.Default) { TransferReceiver(serverSocket, outputFile).run() }
                    val sender =
                        TransferSender(
                            SenderSettings.builder()
                                .address(InetSocketAddress(InetAddress.getLoopbackAddress(), serverSocket.localPort))
                                .totalBytes(totalBytes)
                                .chunkBytes(chunkBytes)
                                .streamCount(streamCount)
                                .batchChunks(batchChunks)
                                .flushMode(flushMode)
                                .build(),
                        )
                    val senderReport = sender.run()
                    val receiverReport = receiver.await()
                    assertEquals(totalBytes, senderReport.header.totalBytes)
                    assertEquals(flushMode == FlushMode.NONE, receiverReport.flushMilliseconds == 0.0)
                }
            }
            return Files.readAllBytes(outputFile.toPath())
        } finally {
            outputFile.delete()
        }
    }

    private fun expectedBytes(totalBytes: Long): ByteArray {
        val bytes = ByteArray(totalBytes.toInt())
        PayloadPattern().fill(0, bytes, bytes.size)
        return bytes
    }

    @Test
    fun transfersTwoMebibytesOverTwoStreamsWithBatchFlush() {
        val total = 2L * 1024 * 1024 + 123
        assertContentEquals(expectedBytes(total), transfer(total, 256 * 1024, 2, 3, FlushMode.BATCH))
    }

    @Test
    fun transfersWithPerChunkFlushAndPerChunkAcknowledgement() {
        val total = 1024L * 1024
        assertContentEquals(expectedBytes(total), transfer(total, 100_000, 3, 1, FlushMode.CHUNK))
    }

    @Test
    fun transfersWhenSomeStreamsOwnNoChunks() {
        val total = 70_000L
        assertContentEquals(expectedBytes(total), transfer(total, 65_536, 4, 8, FlushMode.NONE))
    }

    @Test
    fun failsTheReceiverWhenThePeerClosesInsideAChunk() {
        val outputFile = File.createTempFile("s3-truncated", ".bin")
        try {
            ServerSocket(0, 16, InetAddress.getLoopbackAddress()).use { serverSocket ->
                runBlocking {
                    val receiver = async(Dispatchers.Default) { runCatching { TransferReceiver(serverSocket, outputFile).run() } }
                    val connection =
                        withContext(Dispatchers.IO) {
                            SecureConnection.initiate(StreamSocket.connect(InetSocketAddress(InetAddress.getLoopbackAddress(), serverSocket.localPort)))
                        }
                    connection.start()
                    val header =
                        SessionHeader.builder()
                            .totalBytes(1_000_000)
                            .chunkBytes(500_000)
                            .streamCount(1)
                            .batchChunks(1)
                            .flushMode(FlushMode.NONE)
                            .build()
                    connection.send(header.encode())
                    connection.send(ChunkHeader(0, 500_000).encode())
                    connection.send(ByteArray(1000))
                    connection.awaitDrained()
                    connection.close()
                    val outcome = receiver.await()
                    assertIs<EOFException>(outcome.exceptionOrNull())
                }
            }
        } finally {
            outputFile.delete()
        }
    }

    @Test
    fun rejectsAnEmptyTransportMessageOnTheSendSide() {
        val listeningSocket = ServerSocket(0, 1, InetAddress.getLoopbackAddress())
        listeningSocket.use { serverSocket ->
            val clientSocket = StreamSocket.connect(InetSocketAddress(InetAddress.getLoopbackAddress(), serverSocket.localPort))
            val acceptedSocket = serverSocket.accept()
            val responder = Thread { SecureConnection.respond(acceptedSocket).close() }
            responder.start()
            val connection = SecureConnection.initiate(clientSocket)
            connection.start()
            assertFailsWith<IllegalArgumentException> { runBlocking { connection.send(ByteArray(0)) } }
            connection.close()
            responder.join()
        }
    }

    @Test
    fun rejectsAHeaderWithAnInvalidStreamIndex() {
        assertFailsWith<SpikeProtocolException> {
            SessionHeader.builder()
                .totalBytes(10)
                .chunkBytes(10)
                .streamCount(2)
                .streamIndex(2)
                .batchChunks(1)
                .flushMode(FlushMode.NONE)
                .build()
        }
    }
}
