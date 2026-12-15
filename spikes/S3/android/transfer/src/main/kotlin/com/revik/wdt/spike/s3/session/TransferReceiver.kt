package com.revik.wdt.spike.s3.session

import com.revik.wdt.spike.s3.connection.SecureConnection
import com.revik.wdt.spike.s3.connection.StreamSocket
import com.revik.wdt.spike.s3.measure.CpuUsage
import com.revik.wdt.spike.s3.measure.PeerRole
import com.revik.wdt.spike.s3.measure.RunReport
import com.revik.wdt.spike.s3.wire.ChunkHeader
import com.revik.wdt.spike.s3.wire.FlushMode
import com.revik.wdt.spike.s3.wire.SessionHeader
import com.revik.wdt.spike.s3.wire.SpikeContract
import com.revik.wdt.spike.s3.wire.SpikeProtocolException
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.withContext
import org.bouncycastle.crypto.digests.Blake3Digest
import java.io.File
import java.io.RandomAccessFile
import java.net.ServerSocket
import java.net.Socket
import java.nio.ByteBuffer
import java.nio.channels.FileChannel
import java.util.concurrent.TimeUnit

class TransferReceiver(private val serverSocket: ServerSocket, private val outputFile: File) {
    private class OpenedStream(val connection: SecureConnection, val header: SessionHeader)

    private class StreamOutcome private constructor(val connection: SecureConnection, val header: SessionHeader, val flushNanoseconds: Long) {
        class Builder {
            private var connection: SecureConnection? = null
            private var header: SessionHeader? = null
            private var flushNanoseconds = 0L

            fun connection(connection: SecureConnection) = apply { this.connection = connection }

            fun header(header: SessionHeader) = apply { this.header = header }

            fun flushNanoseconds(flushNanoseconds: Long) = apply { this.flushNanoseconds = flushNanoseconds }

            fun build() =
                StreamOutcome(
                    requireNotNull(connection) { "connection is required" },
                    requireNotNull(header) { "header is required" },
                    flushNanoseconds,
                )
        }

        companion object {
            fun builder() = Builder()
        }
    }

    suspend fun run(): RunReport =
        coroutineScope {
            val firstSocket = withContext(Dispatchers.IO) { StreamSocket.accept(serverSocket, NO_ACCEPT_DEADLINE_MILLISECONDS) }
            val cpuBefore = CpuUsage.sample()
            val startedNanoseconds = System.nanoTime()
            RandomAccessFile(outputFile, "rw").use { randomAccessFile ->
                randomAccessFile.setLength(0)
                receiveSession(randomAccessFile.channel, firstSocket, cpuBefore, startedNanoseconds)
            }
        }

    private suspend fun receiveSession(
        channel: FileChannel,
        firstSocket: Socket,
        cpuBefore: CpuUsage,
        startedNanoseconds: Long,
    ): RunReport =
        coroutineScope {
            val firstOpened = openStream(firstSocket)
            val completionMark = CompletionMark(firstOpened.header.streamCount)
            val outcomes = mutableListOf<Deferred<StreamOutcome>>()
            val openedConnections = mutableListOf(firstOpened.connection)
            try {
                outcomes += async(Dispatchers.IO) { receiveStream(firstOpened, channel, completionMark) }
                repeat(firstOpened.header.streamCount - 1) { _ ->
                    val socket = withContext(Dispatchers.IO) { StreamSocket.accept(serverSocket, SpikeContract.SOCKET_TIMEOUT_MILLISECONDS) }
                    outcomes += async(Dispatchers.IO) {
                        val opened = openStream(socket)
                        synchronized(openedConnections) { openedConnections += opened.connection }
                        if (!opened.header.sameSessionAs(firstOpened.header)) {
                            throw SpikeProtocolException("stream ${opened.header.streamIndex} repeats a different session header")
                        }
                        receiveStream(opened, channel, completionMark)
                    }
                }
                finishSession(outcomes.awaitAll(), channel, completionMark, cpuBefore, startedNanoseconds, firstOpened.header)
            } finally {
                synchronized(openedConnections) { openedConnections.toList() }.forEach { connection -> connection.close() }
            }
        }

    private suspend fun finishSession(
        outcomes: List<StreamOutcome>,
        channel: FileChannel,
        completionMark: CompletionMark,
        cpuBefore: CpuUsage,
        startedNanoseconds: Long,
        firstHeader: SessionHeader,
    ): RunReport {
        val sorted = outcomes.sortedBy { outcome -> outcome.header.streamIndex }
        sorted.forEachIndexed { expectedIndex, outcome ->
            if (outcome.header.streamIndex != expectedIndex) {
                throw SpikeProtocolException("stream index ${outcome.header.streamIndex} announced twice or missing")
            }
        }
        if (channel.size() != firstHeader.totalBytes) {
            throw SpikeProtocolException("output file has ${channel.size()} bytes, expected ${firstHeader.totalBytes}")
        }
        val mark = completionMark.take()
        val cpu = mark.cpuUsage.since(cpuBefore)
        val digest = withContext(Dispatchers.IO) { digestOfFile(channel) }
        sorted.first().connection.send(digest)
        sorted.first().connection.awaitDrained()
        val flushNanoseconds = sorted.sumOf { outcome -> outcome.flushNanoseconds }
        return RunReport.builder()
            .role(PeerRole.RECEIVE)
            .header(firstHeader)
            .wallMilliseconds(nanosecondsToMilliseconds(mark.nanoseconds - startedNanoseconds))
            .cpu(cpu)
            .flushMilliseconds(nanosecondsToMilliseconds(flushNanoseconds))
            .digestMilliseconds(nanosecondsToMilliseconds(System.nanoTime() - mark.nanoseconds))
            .build()
    }

    private suspend fun openStream(socket: Socket): OpenedStream {
        val connection = withContext(Dispatchers.IO) { SecureConnection.respond(socket) }
        connection.start()
        return OpenedStream(connection, SessionHeader.decode(connection.receive()))
    }

    private suspend fun receiveStream(opened: OpenedStream, channel: FileChannel, completionMark: CompletionMark): StreamOutcome {
        val header = opened.header
        val connection = opened.connection
        val chunkBuffer = ByteArray(header.chunkBytes)
        var flushNanoseconds = 0L
        for (position in 0 until header.streamChunkCount) {
            val chunkIndex = header.streamChunkIndex(position)
            val chunkLength = header.chunkLength(chunkIndex)
            val announced = ChunkHeader.decode(connection.receive())
            if (announced.chunkIndex != chunkIndex || announced.chunkLength != chunkLength) {
                throw SpikeProtocolException("unexpected chunk header ${announced.chunkIndex}/${announced.chunkLength}, expected $chunkIndex/$chunkLength")
            }
            var filled = 0
            while (filled < chunkLength) {
                val segment = connection.receive()
                if (segment.isEmpty()) {
                    throw SpikeProtocolException("empty transport message inside chunk $chunkIndex")
                }
                if (filled + segment.size > chunkLength) {
                    throw SpikeProtocolException("chunk $chunkIndex overruns its length")
                }
                System.arraycopy(segment, 0, chunkBuffer, filled, segment.size)
                filled += segment.size
            }
            writeFully(channel, ByteBuffer.wrap(chunkBuffer, 0, chunkLength), header.chunkOffset(chunkIndex))
            val isBatchBoundary = header.isBatchBoundary(position)
            val mustFlush =
                when (header.flushMode) {
                    FlushMode.NONE -> false
                    FlushMode.CHUNK -> true
                    FlushMode.BATCH -> isBatchBoundary
                }
            if (mustFlush) {
                val flushStarted = System.nanoTime()
                channel.force(false)
                flushNanoseconds += System.nanoTime() - flushStarted
            }
            if (isBatchBoundary) {
                connection.send(ByteBuffer.allocate(SpikeContract.ACKNOWLEDGEMENT_BYTES).putLong(chunkIndex).array())
            }
        }
        connection.awaitDrained()
        completionMark.recordStreamFinished()
        return StreamOutcome.builder().connection(connection).header(header).flushNanoseconds(flushNanoseconds).build()
    }

    private fun writeFully(channel: FileChannel, buffer: ByteBuffer, offset: Long) {
        var position = offset
        while (buffer.hasRemaining()) {
            position += channel.write(buffer, position)
        }
    }

    private fun digestOfFile(channel: FileChannel): ByteArray {
        val digest = Blake3Digest()
        val buffer = ByteBuffer.allocate(SpikeContract.BYTES_PER_MEBIBYTE.toInt())
        var position = 0L
        while (true) {
            buffer.clear()
            val read = channel.read(buffer, position)
            if (read <= 0) {
                break
            }
            digest.update(buffer.array(), 0, read)
            position += read
        }
        val output = ByteArray(SpikeContract.DIGEST_BYTES)
        digest.doFinal(output, 0)
        return output
    }

    private fun nanosecondsToMilliseconds(nanoseconds: Long): Double = nanoseconds.toDouble() / TimeUnit.MILLISECONDS.toNanos(1)

    private companion object {
        const val NO_ACCEPT_DEADLINE_MILLISECONDS = 0
    }
}
