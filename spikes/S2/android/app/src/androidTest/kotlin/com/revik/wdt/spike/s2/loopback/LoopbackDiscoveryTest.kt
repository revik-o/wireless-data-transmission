package com.revik.wdt.spike.s2.loopback

import android.os.Build
import com.revik.wdt.spike.s2.DiscoveryConstants
import com.revik.wdt.spike.s2.DiscoveryMessage
import com.revik.wdt.spike.s2.DiscoveryMessageCodec
import com.revik.wdt.spike.s2.MulticastLockHolder
import com.revik.wdt.spike.s2.support.DiscoveryFixture
import com.revik.wdt.spike.s2.support.LocalNetworkAccess
import com.revik.wdt.spike.s2.support.MeasurementReport
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class LoopbackDiscoveryTest {
    @Test
    fun accessIsOpenForLoopbackPhase() {
        MeasurementReport.record("loopbackPhaseAccess", LocalNetworkAccess.describe())
        assertFalse(LocalNetworkAccess.isBlocked)
    }

    @Test
    fun multicastBeaconReachesOtherPeerOnSameDevice() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon()).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                sender.sendToGroup(DiscoveryMessageCodec.encodeBeacon(DiscoveryFixture.firstBeacon()))
                val datagram = receiver.awaitBeaconFrom(DiscoveryFixture.FIRST_FINGERPRINT, DiscoveryFixture.RECEIVE_WAIT_MILLISECONDS)
                assertNotNull(datagram)
                assertEquals(DiscoveryMessage.BeaconMessage(DiscoveryFixture.firstBeacon()), datagram.message)
                MeasurementReport.record("multicastLoopbackSource", datagram.source.address.hostAddress.orEmpty())
            }
        }
    }

    @Test
    fun ownBeaconIsDroppedByFingerprint() {
        DiscoveryFixture.receiver(DiscoveryFixture.firstBeacon()).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                sender.sendToGroup(DiscoveryMessageCodec.encodeBeacon(DiscoveryFixture.firstBeacon()))
                assertNull(receiver.awaitDatagram(DiscoveryFixture.SILENCE_WAIT_MILLISECONDS))
                assertEquals(1, receiver.droppedOwnBeaconCount)
            }
        }
    }

    @Test
    fun multicastQueryIsAnsweredWithUnicastBeacon() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon()).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                sender.sendToGroup(DiscoveryMessageCodec.encodeQuery())
                val reply = sender.awaitBeaconFrom(DiscoveryFixture.SECOND_FINGERPRINT)
                assertEquals(DiscoveryMessage.BeaconMessage(DiscoveryFixture.secondBeacon()), reply.message)
                assertEquals(DiscoveryConstants.DISCOVERY_PORT, reply.source.port)
                Thread.sleep(DUPLICATE_WINDOW_MILLISECONDS)
                MeasurementReport.record("multicastQueryAnswerCount", receiver.answeredQueryCount.toString())
                assertEquals(1, receiver.answeredQueryCount)
            }
        }
    }

    @Test
    fun broadcastBeaconReachesReceiverThatNeverJoinedTheGroup() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon(), shouldJoinGroup = false).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                sender.sendToBroadcast(DiscoveryMessageCodec.encodeBeacon(DiscoveryFixture.firstBeacon()))
                val datagram = receiver.awaitBeaconFrom(DiscoveryFixture.FIRST_FINGERPRINT, DiscoveryFixture.RECEIVE_WAIT_MILLISECONDS)
                assertNotNull(datagram)
                MeasurementReport.record("broadcastLoopbackSource", datagram.source.address.hostAddress.orEmpty())
            }
        }
    }

    @Test
    fun broadcastQueryIsAnsweredWithUnicastBeacon() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon(), shouldJoinGroup = false).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                sender.sendToBroadcast(DiscoveryMessageCodec.encodeQuery())
                val reply = sender.awaitBeaconFrom(DiscoveryFixture.SECOND_FINGERPRINT)
                assertEquals(DiscoveryMessage.BeaconMessage(DiscoveryFixture.secondBeacon()), reply.message)
                Thread.sleep(DUPLICATE_WINDOW_MILLISECONDS)
                assertEquals(1, receiver.answeredQueryCount)
            }
        }
    }

    @Test
    fun unicastBeaconReachesReceiverOnOwnAddress() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon(), listenPort = UNICAST_PORT, shouldJoinGroup = false).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                val address = DiscoveryFixture.located().address
                sender.sendToAddress(DiscoveryMessageCodec.encodeBeacon(DiscoveryFixture.firstBeacon()), address, UNICAST_PORT)
                assertNotNull(receiver.awaitBeaconFrom(DiscoveryFixture.FIRST_FINGERPRINT, DiscoveryFixture.RECEIVE_WAIT_MILLISECONDS))
            }
        }
    }

    @Test
    fun multicastLockIsHeldWhileDiscoveringAndReleasedAfter() {
        val lock = MulticastLockHolder(DiscoveryFixture.context)
        assertFalse(lock.isHeld)
        lock.acquire()
        assertTrue(lock.isHeld)
        lock.release()
        assertFalse(lock.isHeld)
    }

    @Test
    fun multicastLoopbackWorksWithoutMulticastLockOnEmulator() {
        val lock = MulticastLockHolder(DiscoveryFixture.context)
        assertFalse(lock.isHeld)
        assertMulticastLoopbackDelivers()
    }

    @Test
    fun multicastLoopbackWorksWhileMulticastLockIsHeld() {
        val lock = MulticastLockHolder(DiscoveryFixture.context)
        lock.acquire()
        try {
            assertTrue(lock.isHeld)
            assertMulticastLoopbackDelivers()
        } finally {
            lock.release()
        }
        assertFalse(lock.isHeld)
    }

    private fun assertMulticastLoopbackDelivers() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon()).use { receiver ->
            DiscoveryFixture.sender().use { sender ->
                sender.sendToGroup(DiscoveryMessageCodec.encodeBeacon(DiscoveryFixture.firstBeacon()))
                assertNotNull(receiver.awaitBeaconFrom(DiscoveryFixture.FIRST_FINGERPRINT, DiscoveryFixture.RECEIVE_WAIT_MILLISECONDS))
            }
        }
    }

    @Test
    fun receiverWithoutGroupMembershipGetsNoGroupTraffic() {
        DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon()).use { groupMemberReceiver ->
            DiscoveryFixture.receiver(DiscoveryFixture.secondBeacon(), listenPort = UNICAST_PORT, shouldJoinGroup = false).use { silentReceiver ->
                DiscoveryFixture.sender().use { sender ->
                    sender.sendToGroup(DiscoveryMessageCodec.encodeBeacon(DiscoveryFixture.firstBeacon()), UNICAST_PORT)
                    val datagram = silentReceiver.awaitBeaconFrom(DiscoveryFixture.FIRST_FINGERPRINT, DiscoveryFixture.SILENCE_WAIT_MILLISECONDS)
                    MeasurementReport.record("nonMemberReceivedGroupTraffic", (datagram != null).toString())
                    assertNull(datagram)
                }
            }
        }
    }

    @Test
    fun datagramSocketsAreBoundToWifiNetworkFromApi22() {
        DiscoveryFixture.sender().use { sender ->
            MeasurementReport.record("senderBoundToWifiNetwork", sender.boundToWifiNetwork.toString())
            assertEquals(Build.VERSION.SDK_INT >= 22, sender.boundToWifiNetwork)
        }
    }

    companion object {
        private const val UNICAST_PORT = 47301
        private const val DUPLICATE_WINDOW_MILLISECONDS = 500L
    }
}
