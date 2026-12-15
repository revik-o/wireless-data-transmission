package com.revik.wdt.spike.s2

import java.io.Closeable
import java.io.IOException
import java.net.InetAddress
import java.net.DatagramPacket
import java.net.InetSocketAddress
import java.net.MulticastSocket
import java.net.SocketTimeoutException
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference

class BeaconReceiver(
    private val ownBeacon: Beacon,
    private val located: LocatedInterface,
    private val listenPort: Int,
    private val shouldJoinGroup: Boolean,
    private val shouldAnswerQueries: Boolean,
    private val networkBinder: WifiNetworkBinder?,
) : Closeable {
    private val socket = MulticastSocket(null)
    private val receivedQueue = LinkedBlockingQueue<ReceivedDatagram>()
    private val droppedOwnBeacons = AtomicInteger()
    private val answeredQueries = AtomicInteger()
    private val readerFailure = AtomicReference<IOException>()
    private val readerThread = Thread({ readLoop() }, "beacon-reader-$listenPort")

    @Volatile
    private var isRunning = true

    val droppedOwnBeaconCount: Int
        get() = droppedOwnBeacons.get()

    val answeredQueryCount: Int
        get() = answeredQueries.get()

    val boundToWifiNetwork: Boolean

    init {
        socket.reuseAddress = true
        boundToWifiNetwork = networkBinder?.bind(socket) ?: false
        socket.bind(InetSocketAddress(listenPort))
        socket.soTimeout = DiscoveryConstants.RECEIVE_TIMEOUT_MILLISECONDS
        if (shouldJoinGroup) {
            socket.networkInterface = located.networkInterface
            socket.joinGroup(
                InetSocketAddress(InetAddress.getByName(DiscoveryConstants.GROUP_ADDRESS), listenPort),
                located.networkInterface,
            )
        }
        readerThread.start()
    }

    fun awaitDatagram(timeoutMilliseconds: Long): ReceivedDatagram? {
        throwIfReaderFailed()
        val datagram = receivedQueue.poll(timeoutMilliseconds, TimeUnit.MILLISECONDS)
        throwIfReaderFailed()
        return datagram
    }

    fun awaitBeaconFrom(fingerprint: String, timeoutMilliseconds: Long): ReceivedDatagram? {
        val deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(timeoutMilliseconds)
        while (true) {
            val remainingMilliseconds = TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime())
            if (remainingMilliseconds <= 0) {
                return null
            }
            val datagram = awaitDatagram(remainingMilliseconds) ?: return null
            val message = datagram.message
            if (message is DiscoveryMessage.BeaconMessage && message.beacon.fingerprint == fingerprint) {
                return datagram
            }
        }
    }

    private fun readLoop() {
        val buffer = ByteArray(DiscoveryConstants.MAXIMUM_DATAGRAM_BYTES)
        val packet = DatagramPacket(buffer, buffer.size)
        while (isRunning) {
            try {
                packet.length = buffer.size
                socket.receive(packet)
            } catch (exception: SocketTimeoutException) {
                continue
            } catch (exception: IOException) {
                recordReaderFailure(exception)
                return
            }
            val message = DiscoveryMessageCodec.decode(buffer, packet.length) ?: continue
            val source = InetSocketAddress(packet.address, packet.port)
            try {
                handle(message, source)
            } catch (exception: IOException) {
                recordReaderFailure(exception)
                return
            }
        }
    }

    private fun recordReaderFailure(exception: IOException) {
        if (isRunning) {
            readerFailure.set(exception)
        }
    }

    private fun throwIfReaderFailed() {
        val failure = readerFailure.get()
        if (failure != null) {
            throw IOException("beacon reader stopped on port $listenPort", failure)
        }
    }

    private fun handle(message: DiscoveryMessage, source: InetSocketAddress) {
        when (message) {
            is DiscoveryMessage.BeaconMessage -> {
                if (message.beacon.fingerprint == ownBeacon.fingerprint) {
                    droppedOwnBeacons.incrementAndGet()
                } else {
                    receivedQueue.add(ReceivedDatagram(message, source))
                }
            }
            DiscoveryMessage.QueryMessage -> {
                receivedQueue.add(ReceivedDatagram(message, source))
                if (shouldAnswerQueries) {
                    val reply = DiscoveryMessageCodec.encodeBeacon(ownBeacon)
                    socket.send(DatagramPacket(reply, reply.size, source))
                    answeredQueries.incrementAndGet()
                }
            }
        }
    }

    override fun close() {
        isRunning = false
        socket.close()
        readerThread.join()
        throwIfReaderFailed()
    }
}
