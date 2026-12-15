package com.revik.wdt.spike.s3.device

import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.spike.s3.session.SenderSettings
import com.revik.wdt.spike.s3.session.TransferReceiver
import com.revik.wdt.spike.s3.session.TransferSender
import com.revik.wdt.spike.s3.wire.FlushMode
import com.revik.wdt.spike.s3.wire.PayloadPattern
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import java.io.File
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class DeviceLoopbackTest {
    @Test
    fun transfersEightMebibytesBetweenKotlinPeersOnTheDevice() {
        val outputFile = File(InstrumentationRegistry.getInstrumentation().targetContext.filesDir, "s3-loopback.bin")
        val totalBytes = 8L * 1024 * 1024
        try {
            ServerSocket(0, 16, InetAddress.getByName("127.0.0.1")).use { serverSocket ->
                val senderReport =
                    runBlocking {
                        val receiver = async(Dispatchers.Default) { TransferReceiver(serverSocket, outputFile).run() }
                        val report =
                            TransferSender(
                                SenderSettings.builder()
                                    .address(InetSocketAddress("127.0.0.1", serverSocket.localPort))
                                    .totalBytes(totalBytes)
                                    .chunkBytes(1024 * 1024)
                                    .streamCount(2)
                                    .batchChunks(2)
                                    .flushMode(FlushMode.BATCH)
                                    .build(),
                            ).run()
                        receiver.await()
                        report
                    }
                MeasurementReport.record("report", senderReport.toJsonLine())
            }
            assertEquals(totalBytes, outputFile.length())
            val expected = ByteArray(totalBytes.toInt())
            PayloadPattern().fill(0, expected, expected.size)
            assertTrue(expected.contentEquals(outputFile.readBytes()))
        } finally {
            outputFile.delete()
        }
    }
}
