package com.revik.wdt.app

import android.os.Build
import android.os.Debug
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.revik.wdt.crypto.HandshakePrologue
import com.revik.wdt.crypto.InitiatorHandshake
import com.revik.wdt.crypto.ResponderHandshake
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.crypto.TransportCiphers
import com.revik.wdt.protocol.ProtocolLimits
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

private const val LOG_TAG = "WdtCryptoMeasurement"
private const val LENGTH_PREFIX_BYTES = 2
private const val BULK_BYTES = 16 * 1024 * 1024
private const val SMALL_RECORD_COUNT = 10_000
private const val NANOSECONDS_PER_MILLISECOND = 1_000_000.0

@RunWith(AndroidJUnit4::class)
class CryptoMeasurementTest {
    private val prologue = HandshakePrologue.compose(ByteArray(8) { 1 }, ByteArray(8) { 1 })

    @Test
    fun measuresOneHandshakeOfBothSides() {
        val initiatorKeyPair = StaticKeyPair.generate()
        val responderKeyPair = StaticKeyPair.generate()

        val time =
            milliseconds {
                val (initiatorCiphers, responderCiphers) = handshake(initiatorKeyPair, responderKeyPair)
                initiatorCiphers.close()
                responderCiphers.close()
            }

        report("handshake of both sides, milliseconds: $time")
    }

    @Test
    fun measuresSixteenMebibytesInRecordsOfFullSize() {
        val (initiatorCiphers, responderCiphers) = handshake()

        initiatorCiphers.use { sender -> responderCiphers.use { receiver -> measureBulk(sender, receiver) } }
    }

    @Test
    fun measuresDecryptingTenThousandRecordsOfOneByte() {
        val (initiatorCiphers, responderCiphers) = handshake()

        initiatorCiphers.use { sender -> responderCiphers.use { receiver -> measureSmallRecords(sender, receiver) } }
    }

    private fun measureBulk(
        sender: TransportCiphers,
        receiver: TransportCiphers,
    ) {
        val fullRecord = ByteArray(ProtocolLimits.MAXIMUM_RECORD_PLAINTEXT_BYTES) { index -> index.toByte() }
        val lastRecord = fullRecord.copyOf(BULK_BYTES % fullRecord.size)
        val records = List(BULK_BYTES / fullRecord.size) { fullRecord } + listOf(lastRecord)
        var encryptingNanoseconds = 0L
        var decryptingNanoseconds = 0L
        var decryptedBytes = 0
        records.forEach { record ->
            val beforeEncrypting = System.nanoTime()
            val frame = sender.sendingCipher.encryptFrame(record)
            val beforeDecrypting = System.nanoTime()
            decryptedBytes += receiver.decryptedLength(frame)
            encryptingNanoseconds += beforeDecrypting - beforeEncrypting
            decryptingNanoseconds += System.nanoTime() - beforeDecrypting
        }

        assertEquals(BULK_BYTES, decryptedBytes)
        report(
            "16 MiB in ${records.size} records, milliseconds: " +
                "encrypt ${encryptingNanoseconds / NANOSECONDS_PER_MILLISECOND}, " +
                "decrypt ${decryptingNanoseconds / NANOSECONDS_PER_MILLISECOND}",
        )
    }

    @Suppress("DEPRECATION")
    private fun measureSmallRecords(
        sender: TransportCiphers,
        receiver: TransportCiphers,
    ) {
        val frames = List(SMALL_RECORD_COUNT) { sender.sendingCipher.encryptFrame(ByteArray(1)) }
        var decryptedBytes = 0
        Debug.startAllocCounting()
        Debug.resetThreadAllocSize()
        Debug.resetThreadAllocCount()
        val time =
            milliseconds {
                for (index in frames.indices) decryptedBytes += receiver.decryptedLength(frames[index])
            }
        val allocatedBytes = Debug.getThreadAllocSize()
        val allocationCount = Debug.getThreadAllocCount()
        Debug.stopAllocCounting()

        assertEquals(SMALL_RECORD_COUNT, decryptedBytes)
        report(
            "$SMALL_RECORD_COUNT records of 1 byte: $time milliseconds, " +
                "$allocatedBytes bytes in $allocationCount allocations",
        )
    }

    private fun handshake(
        initiatorKeyPair: StaticKeyPair = StaticKeyPair.generate(),
        responderKeyPair: StaticKeyPair = StaticKeyPair.generate(),
    ): Pair<TransportCiphers, TransportCiphers> {
        val initiator = InitiatorHandshake.start(initiatorKeyPair, prologue)
        val responder = ResponderHandshake.start(responderKeyPair, prologue)
        responder.readFirstMessage(initiator.writeFirstMessage())
        initiator.readSecondMessage(responder.writeSecondMessage())
        responder.readThirdMessage(initiator.writeThirdMessage(ByteArray(32)))
        return initiator.split().transportKeys.takeCiphers() to responder.split().transportKeys.takeCiphers()
    }

    private fun TransportCiphers.decryptedLength(frame: ByteArray): Int =
        receivingCipher.decryptInPlace(frame, LENGTH_PREFIX_BYTES, frame.size - LENGTH_PREFIX_BYTES)

    private fun milliseconds(action: () -> Unit): Double {
        val start = System.nanoTime()
        action()
        return (System.nanoTime() - start) / NANOSECONDS_PER_MILLISECOND
    }

    private fun report(text: String) {
        Log.i(LOG_TAG, "API ${Build.VERSION.SDK_INT}: $text")
    }
}
