package com.revik.wdt.spike.s3.session

import com.revik.wdt.spike.s3.connection.SecureConnection
import com.revik.wdt.spike.s3.connection.StreamSocket
import com.revik.wdt.spike.s3.measure.CpuUsage
import com.revik.wdt.spike.s3.measure.PeerRole
import com.revik.wdt.spike.s3.measure.RunReport
import com.revik.wdt.spike.s3.wire.AcknowledgementWindow
import com.revik.wdt.spike.s3.wire.ChunkHeader
import com.revik.wdt.spike.s3.wire.PayloadPattern
import com.revik.wdt.spike.s3.wire.SessionHeader
import com.revik.wdt.spike.s3.wire.SpikeContract
import com.revik.wdt.spike.s3.wire.SpikeProtocolException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.withContext
import java.nio.ByteBuffer
import java.util.concurrent.TimeUnit

class TransferSender(private val settings: SenderSettings) {
    suspend fun run(): RunReport =
        coroutineScope {
            val expectedDigest = withContext(Dispatchers.Default) { PayloadPattern().expectedDigest(settings.totalBytes) }
            val cpuBefore = CpuUsage.sample()
            val startedNanoseconds = System.nanoTime()
            val completionMark = CompletionMark(settings.streamCount)
            val receivedDigests =
                (0 until settings.streamCount)
                    .map { streamIndex -> async(Dispatchers.Default) { sendStream(settings.headerForStream(streamIndex), completionMark) } }
                    .awaitAll()
            val mark = completionMark.take()
            val digestMilliseconds = nanosecondsToMilliseconds(System.nanoTime() - mark.nanoseconds)
            val receivedDigest = receivedDigests.firstOrNull { digest -> digest != null }
            if (receivedDigest == null || !receivedDigest.contentEquals(expectedDigest)) {
                throw SpikeProtocolException("the receiver digest does not match the generated payload")
            }
            RunReport.builder()
                .role(PeerRole.SEND)
                .header(settings.headerForStream(0))
                .wallMilliseconds(nanosecondsToMilliseconds(mark.nanoseconds - startedNanoseconds))
                .cpu(mark.cpuUsage.since(cpuBefore))
                .digestMilliseconds(digestMilliseconds)
                .build()
        }

    private suspend fun sendStream(header: SessionHeader, completionMark: CompletionMark): ByteArray? {
        val connection =
            withContext(Dispatchers.IO) { SecureConnection.initiate(StreamSocket.connect(settings.address)) }
        connection.use { _ ->
            connection.start()
            connection.send(header.encode())
            sendChunks(connection, header)
            connection.awaitDrained()
            completionMark.recordStreamFinished()
            if (header.streamIndex != 0) {
                return null
            }
            val digest = connection.receive()
            if (digest.size != SpikeContract.DIGEST_BYTES) {
                throw SpikeProtocolException("digest has ${digest.size} bytes")
            }
            return digest
        }
    }

    private suspend fun sendChunks(connection: SecureConnection, header: SessionHeader) {
        val pattern = PayloadPattern()
        val chunkBuffer = ByteArray(header.chunkBytes)
        val window = AcknowledgementWindow(SpikeContract.MAXIMUM_UNACKNOWLEDGED_BATCHES)
        for (position in 0 until header.streamChunkCount) {
            if (position % header.batchChunks == 0L) {
                while (window.isFull) {
                    receiveAcknowledgement(connection, header, window.nextAcknowledgedBatch)
                    window.recordBatchAcknowledged()
                }
            }
            val chunkIndex = header.streamChunkIndex(position)
            val chunkLength = header.chunkLength(chunkIndex)
            pattern.fill(header.chunkOffset(chunkIndex), chunkBuffer, chunkLength)
            connection.send(ChunkHeader(chunkIndex, chunkLength).encode())
            var segmentStart = 0
            while (segmentStart < chunkLength) {
                val segmentEnd = minOf(segmentStart + SpikeContract.MAXIMUM_PLAINTEXT_BYTES, chunkLength)
                connection.send(chunkBuffer.copyOfRange(segmentStart, segmentEnd))
                segmentStart = segmentEnd
            }
            if (header.isBatchBoundary(position)) {
                window.recordBatchSent()
            }
        }
        while (window.hasUnacknowledgedBatches) {
            receiveAcknowledgement(connection, header, window.nextAcknowledgedBatch)
            window.recordBatchAcknowledged()
        }
    }

    private suspend fun receiveAcknowledgement(connection: SecureConnection, header: SessionHeader, batchNumber: Long) {
        val message = connection.receive()
        if (message.size != SpikeContract.ACKNOWLEDGEMENT_BYTES) {
            throw SpikeProtocolException("acknowledgement has ${message.size} bytes")
        }
        val expectedIndex = header.streamChunkIndex(header.batchLastPosition(batchNumber))
        val receivedIndex = ByteBuffer.wrap(message).getLong()
        if (receivedIndex != expectedIndex) {
            throw SpikeProtocolException("acknowledged chunk $receivedIndex but expected $expectedIndex")
        }
    }

    private fun nanosecondsToMilliseconds(nanoseconds: Long): Double = nanoseconds.toDouble() / TimeUnit.MILLISECONDS.toNanos(1)
}
