package com.revik.wdt.spike.s3.device

import com.revik.wdt.spike.s3.connection.StreamSocket
import com.revik.wdt.spike.s3.session.SenderSettings
import com.revik.wdt.spike.s3.session.TransferSender
import com.revik.wdt.spike.s3.wire.FlushMode
import com.revik.wdt.spike.s3.wire.SpikeContract
import kotlinx.coroutines.runBlocking
import kotlin.test.Test
import kotlin.test.assertTrue

class EmulatorSenderTest {
    @Test
    fun sendsPayloadToHostPeer() {
        val settings =
            SenderSettings.builder()
                .address(StreamSocket.parseAddress("${MeasurementReport.argument("hostAddress")}:${MeasurementReport.argument("hostPort")}"))
                .totalBytes(MeasurementReport.argument("totalMebibytes").toLong() * SpikeContract.BYTES_PER_MEBIBYTE)
                .chunkBytes((MeasurementReport.argument("chunkMebibytes").toLong() * SpikeContract.BYTES_PER_MEBIBYTE).toInt())
                .streamCount(MeasurementReport.argument("streams").toInt())
                .batchChunks(MeasurementReport.argument("batch").toLong())
                .flushMode(FlushMode.fromCommandLineName(MeasurementReport.argument("flush")))
                .build()

        val report = runBlocking { TransferSender(settings).run() }

        MeasurementReport.record("report", report.toJsonLine())
        assertTrue(report.mebibytesPerSecond > 0)
    }
}
