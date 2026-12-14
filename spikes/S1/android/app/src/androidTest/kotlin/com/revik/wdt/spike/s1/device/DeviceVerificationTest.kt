package com.revik.wdt.spike.s1.device

import android.os.Build
import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.spike.s1.contract.ContractInitiator
import com.revik.wdt.spike.s1.contract.ContractOutcome
import com.revik.wdt.spike.s1.contract.ContractResponder
import com.revik.wdt.spike.s1.verification.Blake3VectorSuite
import com.revik.wdt.spike.s1.verification.ClassLoaderReport
import com.revik.wdt.spike.s1.verification.NoiseVectorSuite
import com.revik.wdt.spike.s1.verification.PrimitiveVectorSuite
import com.revik.wdt.spike.s1.verification.ThroughputReport
import com.revik.wdt.spike.s1.verification.ThroughputSettings
import org.bouncycastle.crypto.digests.Blake3Digest
import org.junit.Test
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.TimeUnit
import kotlin.test.assertEquals
import kotlin.test.assertSame
import kotlin.test.assertTrue

class DeviceVerificationTest {
    @Test
    @Suppress("DEPRECATION")
    fun noiseXxVectorsMatchOnThisDevice() {
        DeviceLog.line("device api ${Build.VERSION.SDK_INT} abi ${Build.CPU_ABI}")
        NoiseVectorSuite.RESOURCE_NAMES.forEach { resourceName -> DeviceLog.line(NoiseVectorSuite.run(resourceName)) }
    }

    @Test
    fun primitiveVectorsMatchOnThisDevice() {
        PrimitiveVectorSuite.runAll().forEach { line -> DeviceLog.line(line) }
    }

    @Test
    fun blake3VectorsMatchOnThisDevice() {
        DeviceLog.line(Blake3VectorSuite.run())
    }

    @Test
    fun bouncyCastleClassesLoadFromTheApplicationAndNotFromThePlatform() {
        val report = ClassLoaderReport.generate()
        report.lines.forEach { line -> DeviceLog.line(line) }
        val applicationLoader = InstrumentationRegistry.getInstrumentation().targetContext.classLoader
        assertSame(applicationLoader, Blake3Digest::class.java.classLoader)
        assertTrue(report.allFromApplication)
    }

    @Test
    fun kotlinInitiatorAndKotlinResponderCompleteTheContractOnThisDevice() {
        val executor = Executors.newSingleThreadExecutor()
        try {
            ServerSocket(0, 1, InetAddress.getByName("127.0.0.1")).use { serverSocket ->
                val responderOutcome: Future<ContractOutcome> =
                    executor.submit(Callable { ContractResponder().acceptAndRun(serverSocket) })
                val initiatorOutcome =
                    ContractInitiator().connectAndRun(InetSocketAddress("127.0.0.1", serverSocket.localPort))
                val responderResult = responderOutcome.get(CONTRACT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
                DeviceLog.line("handshake-hash ${initiatorOutcome.handshakeHashHexadecimal}")
                assertEquals(initiatorOutcome.handshakeHashHexadecimal, responderResult.handshakeHashHexadecimal)
            }
        } finally {
            executor.shutdownNow()
        }
    }

    @Test
    fun throughputAndHandshakeTimeOnThisDevice() {
        ThroughputReport(DEVICE_THROUGHPUT_SETTINGS).generateLines().forEach { line -> DeviceLog.line("throughput $line") }
    }

    private companion object {
        const val CONTRACT_TIMEOUT_SECONDS = 300L
        val DEVICE_THROUGHPUT_SETTINGS =
            ThroughputSettings(chaChaMessagesPerRun = 50, chaChaWarmUpMessages = 20, repeatedRuns = 3, handshakeWarmUpRuns = 20)
    }
}
