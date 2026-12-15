package com.revik.wdt.spike.s2

import java.io.Closeable
import java.net.DatagramPacket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.MulticastSocket
import java.net.SocketTimeoutException
import java.util.concurrent.TimeUnit

class BeaconSender(
    private val located: LocatedInterface,
    networkBinder: WifiNetworkBinder?,
) : Closeable {
    private val socket = MulticastSocket(null)

    val boundToWifiNetwork: Boolean

    init {
        boundToWifiNetwork = networkBinder?.bind(socket) ?: false
        socket.bind(InetSocketAddress(0))
        socket.networkInterface = located.networkInterface
        socket.timeToLive = DiscoveryConstants.TIME_TO_LIVE
        socket.broadcast = true
    }

    val localPort: Int
        get() = socket.localPort

    fun sendToGroup(payload: ByteArray, port: Int = DiscoveryConstants.DISCOVERY_PORT) =
        send(payload, InetAddress.getByName(DiscoveryConstants.GROUP_ADDRESS), port)

    fun sendToBroadcast(payload: ByteArray, port: Int = DiscoveryConstants.DISCOVERY_PORT) =
        send(payload, checkNotNull(located.broadcastAddress) { "interface has no broadcast address" }, port)

    fun sendToAddress(payload: ByteArray, address: InetAddress, port: Int) = send(payload, address, port)

    fun awaitDatagram(timeoutMilliseconds: Int): ReceivedDatagram? {
        socket.soTimeout = timeoutMilliseconds
        val buffer = ByteArray(DiscoveryConstants.MAXIMUM_DATAGRAM_BYTES)
        val packet = DatagramPacket(buffer, buffer.size)
        return try {
            socket.receive(packet)
            val message = DiscoveryMessageCodec.decode(buffer, packet.length) ?: return null
            ReceivedDatagram(message, InetSocketAddress(packet.address, packet.port))
        } catch (exception: SocketTimeoutException) {
            null
        }
    }

    fun awaitBeaconFrom(fingerprint: String, timeoutMilliseconds: Int = DiscoveryConstants.REPLY_TIMEOUT_MILLISECONDS): ReceivedDatagram {
        val deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(timeoutMilliseconds.toLong())
        while (true) {
            val remainingMilliseconds = TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime()).toInt()
            check(remainingMilliseconds > 0) { "no beacon from $fingerprint within $timeoutMilliseconds ms" }
            val datagram = awaitDatagram(remainingMilliseconds) ?: continue
            val message = datagram.message
            if (message is DiscoveryMessage.BeaconMessage && message.beacon.fingerprint == fingerprint) {
                return datagram
            }
        }
    }

    private fun send(payload: ByteArray, address: InetAddress, port: Int) {
        socket.send(DatagramPacket(payload, payload.size, address, port))
    }

    override fun close() {
        socket.close()
    }
}
