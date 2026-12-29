package com.revik.wdt.crypto

import com.sun.management.ThreadMXBean
import java.lang.management.ManagementFactory
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

private const val MARGIN_BYTES = 13

class TransportRecordTest {
    @Test
    fun `encrypts one to 65519 bytes into a frame of exactly its size`() {
        listOf(1, 2, 65_518, 65_519).forEach { length ->
            val frame = sendingCipher().encryptFrame(patternOf(length))

            assertEquals(2 + length + 16, frame.size)
            assertEquals(length + 16, (frame[0].toInt() and 0xff shl 8) or (frame[1].toInt() and 0xff))
            assertContentEquals(referenceCiphertext(patternOf(length)), frame.withoutLengthPrefix())
        }
    }

    @Test
    fun `refuses an empty or oversized plaintext without using a nonce`() {
        val sender = sendingCipher()

        listOf(0, 65_520, 65_521).forEach { length ->
            assertCryptoFailure(CryptoFailure.PLAINTEXT_LENGTH) { sender.encryptFrame(ByteArray(length)) }
        }

        assertContentEquals(referenceCiphertext(patternOf(5)), sender.encryptFrame(patternOf(5)).withoutLengthPrefix())
    }

    @Test
    fun `decrypts in place at an offset with every piece and tag border`() {
        val plaintextLengths = listOf(1, 2, 65_518, 65_519) + (8_175..8_193) + (16_367..16_385)

        plaintextLengths.forEach { length ->
            val ciphertext = referenceCiphertext(patternOf(length))
            val array = surrounded(ciphertext)

            assertEquals(length, receivingCipher().decryptInPlace(array, MARGIN_BYTES, ciphertext.size))

            assertContentEquals(patternOf(length), array.copyOfRange(MARGIN_BYTES, MARGIN_BYTES + length))
            assertMarginsUnchanged(array)
        }
    }

    @Test
    fun `hands the library pieces of at most 8192 bytes`() {
        val pieceLengths = mutableListOf<Int>()
        val receiver = receivingCipher { HookedCipher(beforePiece = { length -> pieceLengths.add(length) }) }

        receiver.decrypted(referenceCiphertext(patternOf(65_519)))

        assertEquals(List(7) { 8_192 } + 8_191, pieceLengths)
    }

    @Test
    fun `decrypting allocates less than one piece`() {
        val threads = ManagementFactory.getThreadMXBean() as ThreadMXBean
        val receiver = receivingCipher()
        val frames = List(20) { index -> referenceCiphertext(patternOf(65_519), index.toULong()) }
        frames.take(19).forEach { frame -> receiver.decryptInPlace(frame, 0, frame.size) }

        val before = threads.currentThreadAllocatedBytes
        receiver.decryptInPlace(frames.last(), 0, frames.last().size)
        val allocated = threads.currentThreadAllocatedBytes - before

        assertTrue(allocated < 8_192, "allocated $allocated bytes")
    }

    @Test
    fun `refuses a frame below 17 or above 65535 bytes although its tag is right`() {
        listOf(0, 65_520, 65_521).forEach { length -> assertRefused(referenceCiphertext(patternOf(length))) }
        assertRefused(ByteArray(0))
        listOf(1, 2).forEach { length ->
            assertEquals(length, receivingCipher().decrypted(referenceCiphertext(patternOf(length))).size)
        }
    }

    @Test
    fun `refuses a flipped bit, zeroes the range, disables the cipher and wipes the key`() {
        val genuine = referenceCiphertext(patternOf(20_000))

        listOf(0, 8_191, 19_999, 20_000, genuine.size - 1).forEach { position ->
            val forged = genuine.copyOf()
            forged[position] = (forged[position].toInt() xor 1).toByte()

            assertRefused(forged)
        }
    }

    @Test
    fun `refuses a replayed, a reordered and a reflected frame`() {
        val first = referenceCiphertext(patternOf(30))
        val second = referenceCiphertext(patternOf(30), 1uL)
        val replayedKey = transportKey.copyOf()
        val replayed = receivingCipher(key = replayedKey).apply { decrypted(first) }
        val keys =
            Exchange()
                .run()
                .initiator.handshake
                .split()
                .transportKeys
        val reflectedKey = keys.receiveKeyReference()
        val pair = keys.takeCiphers()
        val reflected = pair.sendingCipher.encryptFrame(patternOf(30)).withoutLengthPrefix()

        assertRefused(first, replayedKey, replayed)
        assertRefused(second)
        assertRefused(reflected, reflectedKey, pair.receivingCipher)
    }

    @Test
    fun `refuses a range outside the array and leaves the cipher usable`() {
        val receiver = receivingCipher()
        val ciphertext = referenceCiphertext(patternOf(3))
        val outside = listOf(-1 to 19, 0 to ciphertext.size + 1, 1 to ciphertext.size, 0 to -1, Int.MAX_VALUE to 1)

        outside.forEach { (offset, length) ->
            assertFailsWith<IllegalArgumentException> { receiver.decryptInPlace(ciphertext, offset, length) }
        }

        assertContentEquals(patternOf(3), receiver.decrypted(ciphertext))
    }

    private fun surrounded(ciphertext: ByteArray): ByteArray {
        val array = ByteArray(ciphertext.size + 2 * MARGIN_BYTES) { 7 }
        return ciphertext.copyInto(array, MARGIN_BYTES)
    }

    private fun assertMarginsUnchanged(array: ByteArray) {
        val margins = array.take(MARGIN_BYTES) + array.takeLast(MARGIN_BYTES)

        assertTrue(margins.all { byte -> byte == 7.toByte() })
    }

    private fun assertRefused(
        ciphertext: ByteArray,
        key: ByteArray = transportKey.copyOf(),
        receiver: ReceivingCipher = receivingCipher(key = key),
    ) {
        val array = surrounded(ciphertext)

        assertCryptoFailure(CryptoFailure.TRANSPORT_DECRYPTION_FAILED) {
            receiver.decryptInPlace(array, MARGIN_BYTES, ciphertext.size)
        }

        assertTrue(array.copyOfRange(MARGIN_BYTES, MARGIN_BYTES + ciphertext.size).isWiped())
        assertMarginsUnchanged(array)
        assertTrue(key.isWiped())
        assertCryptoFailure(CryptoFailure.TRANSPORT_CIPHER_DISABLED) {
            receiver.decrypted(referenceCiphertext(patternOf(1)))
        }
    }
}
