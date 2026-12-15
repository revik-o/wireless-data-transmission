package com.revik.wdt.spike.s2.crossemulator

import com.revik.wdt.spike.s2.Beacon
import com.revik.wdt.spike.s2.DiscoveryConstants
import com.revik.wdt.spike.s2.DiscoveryMessage
import com.revik.wdt.spike.s2.DiscoveryMessageCodec
import com.revik.wdt.spike.s2.support.DiscoveryFixture
import com.revik.wdt.spike.s2.support.MeasurementReport
import java.net.InetAddress
import java.util.concurrent.TimeUnit
import kotlin.test.Test
import kotlin.test.assertEquals

class CrossEmulatorTest {
    @Test
    fun receiverCollectsBeaconsOfEveryTransportFromOtherEmulator() {
        val received = linkedMapOf<String, String>()
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon(), shouldAnswerQueries = false).use { receiver ->
            MeasurementReport.record("receiverAddress", DiscoveryFixture.located().address.hostAddress.orEmpty())
            val deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(RECEIVER_WINDOW_MILLISECONDS)
            while (System.nanoTime() < deadline) {
                val datagram = receiver.awaitDatagram(RECEIVER_POLL_MILLISECONDS) ?: continue
                val message = datagram.message
                if (message is DiscoveryMessage.BeaconMessage) {
                    received.putIfAbsent(message.beacon.deviceName, datagram.source.toString())
                }
            }
        }
        received.forEach { (deviceName, source) -> MeasurementReport.record("crossEmulatorReceived.$deviceName", source) }
        MeasurementReport.record("crossEmulatorReceivedNames", received.keys.sorted().joinToString(","))
        assertEquals(setOf("via-multicast", "via-unicast"), received.keys, received.toString())
    }

    @Test
    fun senderRepeatsBeaconsOfEveryTransportTowardOtherEmulator() {
        val targetAddress = InetAddress.getByName(DiscoveryFixture.argument("targetAddress", ""))
        DiscoveryFixture.sender().use { sender ->
            repeat(SEND_ROUNDS) { _ ->
                sender.sendToGroup(beaconNamed("via-multicast"))
                sender.sendToBroadcast(beaconNamed("via-broadcast"))
                sender.sendToAddress(beaconNamed("via-unicast"), targetAddress, DiscoveryConstants.DISCOVERY_PORT)
                Thread.sleep(SEND_INTERVAL_MILLISECONDS)
            }
        }
    }

    private fun beaconNamed(deviceName: String): ByteArray =
        DiscoveryMessageCodec.encodeBeacon(Beacon(deviceName, DiscoveryFixture.FIRST_FINGERPRINT, 47100))

    companion object {
        private const val RECEIVER_WINDOW_MILLISECONDS = 10000L
        private const val RECEIVER_POLL_MILLISECONDS = 200L
        private const val SEND_ROUNDS = 8
        private const val SEND_INTERVAL_MILLISECONDS = 500L
    }
}
