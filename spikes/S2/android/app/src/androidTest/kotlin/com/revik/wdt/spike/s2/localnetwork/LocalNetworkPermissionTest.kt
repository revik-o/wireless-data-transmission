package com.revik.wdt.spike.s2.localnetwork

import com.revik.wdt.spike.s2.DiscoveryConstants
import com.revik.wdt.spike.s2.DiscoveryMessageCodec
import com.revik.wdt.spike.s2.support.AttemptOutcome
import com.revik.wdt.spike.s2.support.DiscoveryFixture
import com.revik.wdt.spike.s2.support.LocalNetworkAccess
import com.revik.wdt.spike.s2.support.MeasurementReport
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class LocalNetworkPermissionTest {
    private val hostAddress = DiscoveryFixture.argument("hostAddress", "10.0.2.2")
    private val hostTcpPort = DiscoveryFixture.argument("hostTcpPort", "5037").toInt()
    private val redirectedPort = DiscoveryFixture.argument("redirectedPort", "47102").toInt()
    private val beaconPayload = DiscoveryMessageCodec.encodeBeacon(DiscoveryFixture.firstBeacon())

    @Test
    fun multicastSendIsRefusedWithPermissionDeniedOnlyWhenAccessIsBlocked() {
        val outcome = DiscoveryFixture.sender().use { sender -> AttemptOutcome.of { sender.sendToGroup(beaconPayload) } }
        assertOutcome("multicastSend", outcome)
    }

    @Test
    fun broadcastSendIsRefusedWithPermissionDeniedOnlyWhenAccessIsBlocked() {
        val outcome = DiscoveryFixture.sender().use { sender -> AttemptOutcome.of { sender.sendToBroadcast(beaconPayload) } }
        assertOutcome("broadcastSend", outcome)
    }

    @Test
    fun unicastSendToLanHostIsRefusedWithPermissionDeniedOnlyWhenAccessIsBlocked() {
        val outcome = DiscoveryFixture.sender().use { sender ->
            AttemptOutcome.of { sender.sendToAddress(beaconPayload, InetAddress.getByName(hostAddress), DiscoveryConstants.DISCOVERY_PORT) }
        }
        assertOutcome("unicastSendToLanHost", outcome)
    }

    @Test
    fun unicastSendToOwnInterfaceAddressIsNeverRefused() {
        val outcome = DiscoveryFixture.sender().use { sender ->
            AttemptOutcome.of { sender.sendToAddress(beaconPayload, DiscoveryFixture.located().address, UNUSED_PORT) }
        }
        MeasurementReport.record("unicastSendToOwnAddress", outcome)
        assertEquals("ok", outcome)
    }

    @Test
    fun tcpConnectToLanHostFailsWithoutAccessAndSucceedsWithAccess() {
        val outcome = AttemptOutcome.of {
            Socket().use { socket -> socket.connect(InetSocketAddress(hostAddress, hostTcpPort), TCP_CONNECT_TIMEOUT_MILLISECONDS) }
        }
        MeasurementReport.record("tcpConnectToLanHost", "${LocalNetworkAccess.describe()} $outcome")
        if (LocalNetworkAccess.isBlocked) {
            assertTrue(outcome != "ok", outcome)
        } else {
            assertEquals("ok", outcome)
        }
    }

    @Test
    fun receiverSocketCanBindAndJoinGroupWithoutAccess() {
        val outcome = AttemptOutcome.of { DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon()).close() }
        MeasurementReport.record("receiverBindAndJoin", "${LocalNetworkAccess.describe()} $outcome")
        assertEquals("ok", outcome)
    }

    @Test
    fun loopbackBeaconIsNotDeliveredWhenMulticastSendIsBlocked() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon()).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                val sendOutcome = AttemptOutcome.of { sender.sendToGroup(beaconPayload) }
                val datagram = receiver.awaitBeaconFrom(DiscoveryFixture.FIRST_FINGERPRINT, DiscoveryFixture.SILENCE_WAIT_MILLISECONDS)
                MeasurementReport.record("loopbackDelivered", "${LocalNetworkAccess.describe()} send=$sendOutcome delivered=${datagram != null}")
                assertEquals(!LocalNetworkAccess.isBlocked, datagram != null)
            }
        }
    }

    @Test
    fun hostUnicastPushArrivesOnlyWhenAccessIsAllowed() {
        DiscoveryFixture.receiver(DiscoveryFixture.firstBeacon(), listenPort = redirectedPort, shouldJoinGroup = false).use { receiver ->
            val datagram = receiver.awaitBeaconFrom(DiscoveryFixture.HOST_FINGERPRINT, HOST_PUSH_WAIT_MILLISECONDS)
            MeasurementReport.record("inboundHostUnicast", "${LocalNetworkAccess.describe()} ${datagram?.source}")
            assertEquals(!LocalNetworkAccess.isBlocked, datagram != null)
        }
    }

    @Test
    fun permissionStateMatchesTheInstalledFlavor() {
        MeasurementReport.record("accessState", LocalNetworkAccess.describe())
        assertNotNull(DiscoveryFixture.located())
    }

    private fun assertOutcome(measurementKey: String, outcome: String) {
        MeasurementReport.record(measurementKey, "${LocalNetworkAccess.describe()} $outcome")
        if (LocalNetworkAccess.isBlocked) {
            assertTrue(outcome.contains("EPERM"), outcome)
        } else {
            assertEquals("ok", outcome)
        }
    }

    companion object {
        private const val UNUSED_PORT = 47302
        private const val HOST_PUSH_WAIT_MILLISECONDS = 4000L
        private const val TCP_CONNECT_TIMEOUT_MILLISECONDS = 2000
    }
}
