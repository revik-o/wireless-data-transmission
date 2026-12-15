package com.revik.wdt.spike.s3.crosslanguage

import com.revik.wdt.spike.s3.session.SenderSettings
import com.revik.wdt.spike.s3.session.TransferReceiver
import com.revik.wdt.spike.s3.session.TransferSender
import com.revik.wdt.spike.s3.wire.FlushMode
import com.revik.wdt.spike.s3.wire.PayloadPattern
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import java.io.File
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.nio.file.Files
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertTrue

class KotlinAgainstRustTest {
    private val totalBytes = 8L * 1024 * 1024
    private val chunkMebibytes = 1
    private val streamCount = 2
    private val batchChunks = 2

    private fun assertOutputMatchesPayload(outputFile: File) {
        val expected = ByteArray(totalBytes.toInt())
        PayloadPattern().fill(0, expected, expected.size)
        assertContentEquals(expected, Files.readAllBytes(outputFile.toPath()))
    }

    private fun kotlinSendsToRust(flushMode: FlushMode) {
        val outputFile = File.createTempFile("s3-kotlin-to-rust", ".bin")
        try {
            RustPeerProcess.start("receive", "--listen", "127.0.0.1:0", "--output", outputFile.absolutePath).use { rustReceiver ->
                val port = rustReceiver.readListeningPort()
                val report =
                    runBlocking {
                        TransferSender(
                            SenderSettings.builder()
                                .address(InetSocketAddress(InetAddress.getLoopbackAddress(), port))
                                .totalBytes(totalBytes)
                                .chunkBytes(chunkMebibytes * 1024 * 1024)
                                .streamCount(streamCount)
                                .batchChunks(batchChunks.toLong())
                                .flushMode(flushMode)
                                .build(),
                        ).run()
                    }
                assertTrue(report.mebibytesPerSecond > 0)
                assertTrue(rustReceiver.awaitSuccessfulReport().contains("\"role\":\"receive\""))
            }
            assertOutputMatchesPayload(outputFile)
        } finally {
            outputFile.delete()
        }
    }

    private fun rustSendsToKotlin(flushMode: FlushMode) {
        val outputFile = File.createTempFile("s3-rust-to-kotlin", ".bin")
        try {
            ServerSocket(0, 16, InetAddress.getLoopbackAddress()).use { serverSocket ->
                runBlocking {
                    val receiverReport = async(Dispatchers.Default) { TransferReceiver(serverSocket, outputFile).run() }
                    withContext(Dispatchers.IO) {
                        RustPeerProcess.start(
                            "send",
                            "--connect", "127.0.0.1:${serverSocket.localPort}",
                            "--total-mebibytes", "8",
                            "--chunk-mebibytes", chunkMebibytes.toString(),
                            "--streams", streamCount.toString(),
                            "--batch", batchChunks.toString(),
                            "--flush", flushMode.commandLineName,
                        ).use { rustSender ->
                            assertTrue(rustSender.awaitSuccessfulReport().contains("\"role\":\"send\""))
                        }
                    }
                    assertTrue(receiverReport.await().mebibytesPerSecond > 0)
                }
            }
            assertOutputMatchesPayload(outputFile)
        } finally {
            outputFile.delete()
        }
    }

    @Test
    fun kotlinSenderToRustReceiverWithPerChunkFlush() = kotlinSendsToRust(FlushMode.CHUNK)

    @Test
    fun kotlinSenderToRustReceiverWithPerBatchFlush() = kotlinSendsToRust(FlushMode.BATCH)

    @Test
    fun rustSenderToKotlinReceiverWithPerChunkFlush() = rustSendsToKotlin(FlushMode.CHUNK)

    @Test
    fun rustSenderToKotlinReceiverWithPerBatchFlush() = rustSendsToKotlin(FlushMode.BATCH)
}
