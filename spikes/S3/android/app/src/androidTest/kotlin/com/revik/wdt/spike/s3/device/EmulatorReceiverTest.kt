package com.revik.wdt.spike.s3.device

import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.spike.s3.session.TransferReceiver
import kotlinx.coroutines.runBlocking
import java.io.File
import java.net.InetSocketAddress
import java.net.ServerSocket
import kotlin.test.Test
import kotlin.test.assertTrue

class EmulatorReceiverTest {
    @Test
    fun receivesPayloadFromHostPeerIntoAppStorage() {
        val outputFile = File(InstrumentationRegistry.getInstrumentation().targetContext.filesDir, "s3-received.bin")
        try {
            ServerSocket().use { serverSocket ->
                serverSocket.reuseAddress = true
                serverSocket.bind(InetSocketAddress(MeasurementReport.argument("listenPort").toInt()))
                MeasurementReport.record("listening", serverSocket.localPort.toString())
                val report = runBlocking { TransferReceiver(serverSocket, outputFile).run() }
                MeasurementReport.record("report", report.toJsonLine())
                assertTrue(report.mebibytesPerSecond > 0)
            }
        } finally {
            outputFile.delete()
        }
    }
}
