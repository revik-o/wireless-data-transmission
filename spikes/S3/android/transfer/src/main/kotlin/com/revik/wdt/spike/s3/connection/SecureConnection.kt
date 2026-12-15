package com.revik.wdt.spike.s3.connection

import com.revik.wdt.spike.s3.noise.NoiseTransport
import com.revik.wdt.spike.s3.wire.SpikeContract
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.launch
import java.io.Closeable
import java.net.Socket

class SecureConnection private constructor(
    private val socket: Socket,
    private val framedChannel: FramedChannel,
    private val transport: NoiseTransport,
) : Closeable {
    private sealed interface OutgoingItem {
        class Message(val plaintext: ByteArray) : OutgoingItem

        class DrainMarker(val completed: CompletableDeferred<Unit>) : OutgoingItem
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val incoming = Channel<ByteArray>(SpikeContract.MESSAGE_QUEUE_CAPACITY)
    private val outgoing = Channel<OutgoingItem>(SpikeContract.MESSAGE_QUEUE_CAPACITY)

    @Volatile
    private var isClosing = false

    fun start() {
        scope.launch { readLoop() }
        scope.launch { writeLoop() }
    }

    suspend fun send(plaintext: ByteArray) {
        require(plaintext.isNotEmpty()) { "transport messages are never empty" }
        outgoing.send(OutgoingItem.Message(plaintext))
    }

    suspend fun receive(): ByteArray = incoming.receive()

    suspend fun awaitDrained() {
        val completed = CompletableDeferred<Unit>()
        outgoing.send(OutgoingItem.DrainMarker(completed))
        completed.await()
    }

    private suspend fun readLoop() {
        try {
            while (true) {
                val plaintext = transport.decrypt(framedChannel.readFrame())
                incoming.send(plaintext)
            }
        } catch (failure: Throwable) {
            incoming.close(if (isClosing) null else failure)
        }
    }

    private suspend fun writeLoop() {
        try {
            for (item in outgoing) {
                when (item) {
                    is OutgoingItem.Message -> framedChannel.writeFrame(transport.encrypt(item.plaintext))
                    is OutgoingItem.DrainMarker -> item.completed.complete(Unit)
                }
            }
        } catch (failure: Throwable) {
            val cause = if (isClosing) null else failure
            outgoing.close(cause)
            failPendingMarkers(failure)
        }
    }

    private fun failPendingMarkers(failure: Throwable) {
        while (true) {
            val item = outgoing.tryReceive().getOrNull() ?: return
            if (item is OutgoingItem.DrainMarker) {
                item.completed.completeExceptionally(failure)
            }
        }
    }

    override fun close() {
        isClosing = true
        scope.cancel()
        socket.close()
    }

    companion object {
        fun initiate(socket: Socket): SecureConnection {
            val framedChannel = FramedChannel(socket.getInputStream(), socket.getOutputStream())
            return SecureConnection(socket, framedChannel, NoiseHandshakeDriver().initiate(framedChannel))
        }

        fun respond(socket: Socket): SecureConnection {
            val framedChannel = FramedChannel(socket.getInputStream(), socket.getOutputStream())
            return SecureConnection(socket, framedChannel, NoiseHandshakeDriver().respond(framedChannel))
        }
    }
}
