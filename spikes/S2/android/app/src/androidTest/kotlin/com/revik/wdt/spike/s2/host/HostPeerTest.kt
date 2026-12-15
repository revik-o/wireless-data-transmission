package com.revik.wdt.spike.s2.host

import com.revik.wdt.spike.s2.DiscoveryMessageCodec
import com.revik.wdt.spike.s2.Beacon
import com.revik.wdt.spike.s2.support.AttemptOutcome
import com.revik.wdt.spike.s2.support.DiscoveryFixture
import com.revik.wdt.spike.s2.support.LocalNetworkAccess
import com.revik.wdt.spike.s2.support.MeasurementReport
import java.net.InetAddress
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull

class HostPeerTest {
    private val hostAddress = DiscoveryFixture.argument("hostAddress", "10.0.2.2")
    private val hostPort = DiscoveryFixture.argument("hostPort", "47001").toInt()
    private val redirectedPort = DiscoveryFixture.argument("redirectedPort", "47102").toInt()

    @Test
    fun unicastQueryToHostIsAnsweredThroughNat() {
        DiscoveryFixture.sender().use { sender ->
            sender.sendToAddress(DiscoveryMessageCodec.encodeQuery(), InetAddress.getByName(hostAddress), hostPort)
            val reply = sender.awaitBeaconFrom(DiscoveryFixture.HOST_FINGERPRINT)
            MeasurementReport.record("hostReplySource", "${reply.source.address.hostAddress}:${reply.source.port}")
        }
    }

    @Test
    fun deviceBeaconsOfEveryTransportAreSentTowardHost() {
        DiscoveryFixture.sender().use { sender ->
            val outcomes = listOf(
                "viaMulticast" to AttemptOutcome.of { sender.sendToGroup(hostBeacon("via-multicast")) },
                "viaBroadcast" to AttemptOutcome.of { sender.sendToBroadcast(hostBeacon("via-broadcast")) },
                "viaUnicast" to AttemptOutcome.of {
                    sender.sendToAddress(hostBeacon("via-unicast"), InetAddress.getByName(hostAddress), hostPort)
                },
            )
            outcomes.forEach { (transport, outcome) -> MeasurementReport.record("deviceSend.$transport", outcome) }
            assertEquals(listOf("ok", "ok", "ok"), outcomes.map { (_, outcome) -> outcome })
        }
    }

    @Test
    fun multicastQueryFromDeviceDoesNotReachHost() {
        DiscoveryFixture.sender().use { sender ->
            sender.sendToGroup(DiscoveryMessageCodec.encodeQuery())
            val reply = sender.awaitDatagram(DiscoveryFixture.SILENCE_WAIT_MILLISECONDS.toInt())
            MeasurementReport.record("multicastQueryReply", reply?.source.toString())
            assertNull(reply)
        }
    }

    @Test
    fun broadcastQueryFromDeviceReachesHostAndIsAnsweredThroughNat() {
        DiscoveryFixture.sender().use { sender ->
            sender.sendToBroadcast(DiscoveryMessageCodec.encodeQuery())
            val reply = sender.awaitBeaconFrom(DiscoveryFixture.HOST_FINGERPRINT)
            MeasurementReport.record("broadcastQueryReplySource", "${reply.source.address.hostAddress}:${reply.source.port}")
        }
    }

    @Test
    fun hostUnicastBeaconReachesDeviceThroughRedirection() {
        DiscoveryFixture.receiver(DiscoveryFixture.firstBeacon(), listenPort = redirectedPort, shouldJoinGroup = false).use { receiver ->
            val datagram = receiver.awaitBeaconFrom(DiscoveryFixture.HOST_FINGERPRINT, HOST_PUSH_WAIT_MILLISECONDS)
            MeasurementReport.record("hostUnicastPushArrived", "${LocalNetworkAccess.describe()} ${datagram?.source}")
            assertNotNull(datagram)
        }
    }

    @Test
    fun hostMulticastBeaconDoesNotReachDevice() {
        DiscoveryFixture.receiver(DiscoveryFixture.firstBeacon()).use { receiver ->
            val datagram = receiver.awaitBeaconFrom(DiscoveryFixture.HOST_FINGERPRINT, HOST_PUSH_WAIT_MILLISECONDS)
            MeasurementReport.record("hostMulticastPushArrived", datagram?.source.toString())
            assertNull(datagram)
        }
    }

    private fun hostBeacon(deviceName: String): ByteArray =
        DiscoveryMessageCodec.encodeBeacon(Beacon(deviceName, DiscoveryFixture.FIRST_FINGERPRINT, 47100))

    companion object {
        private const val HOST_PUSH_WAIT_MILLISECONDS = 4000L
    }
}
