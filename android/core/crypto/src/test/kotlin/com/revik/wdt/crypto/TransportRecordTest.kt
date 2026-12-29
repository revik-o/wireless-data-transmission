package com.revik.wdt.crypto

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

private const val MARGIN_BYTES = 13

class TransportRecordTest {
    @Test
    fun encryptsOneTo65519BytesIntoAFrameOfExactlyItsSize() {
        listOf(1, 2, 65_518, 65_519).forEach { length ->
            val frame = sendingCipher().encryptFrame(patternOf(length))

            assertEquals(2 + length + 16, frame.size)
            assertEquals(length + 16, (frame[0].toInt() and 0xff shl 8) or (frame[1].toInt() and 0xff))
            assertContentEquals(referenceCiphertext(patternOf(length)), frame.withoutLengthPrefix())
        }
    }

    @Test
    fun refusesAnEmptyOrOversizedPlaintextWithoutUsingANonce() {
        val sender = sendingCipher()

        listOf(0, 65_520, 65_521).forEach { length ->
            assertCryptoFailure(CryptoFailure.PLAINTEXT_LENGTH) { sender.encryptFrame(ByteArray(length)) }
        }

        assertContentEquals(referenceCiphertext(patternOf(5)), sender.encryptFrame(patternOf(5)).withoutLengthPrefix())
    }

    @Test
    fun decryptsInPlaceAtAnOffsetWithEveryPieceAndTagBorder() {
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
    fun handsTheLibraryPiecesOfAtMost8192Bytes() {
        val pieceLengths = mutableListOf<Int>()
        val receiver = receivingCipher { HookedCipher(beforePiece = { length -> pieceLengths.add(length) }) }

        receiver.decrypted(referenceCiphertext(patternOf(65_519)))

        assertEquals(List(7) { 8_192 } + 8_191, pieceLengths)
    }

    @Test
    fun refusesAFrameBelow17OrAbove65535BytesAlthoughItsTagIsRight() {
        listOf(0, 65_520, 65_521).forEach { length -> assertRefused(referenceCiphertext(patternOf(length))) }
        assertRefused(ByteArray(0))
        listOf(1, 2).forEach { length ->
            assertEquals(length, receivingCipher().decrypted(referenceCiphertext(patternOf(length))).size)
        }
    }

    @Test
    fun refusesAFlippedBitZeroesTheRangeDisablesTheCipherAndWipesTheKey() {
        val genuine = referenceCiphertext(patternOf(20_000))

        listOf(0, 8_191, 19_999, 20_000, genuine.size - 1).forEach { position ->
            val forged = genuine.copyOf()
            forged[position] = (forged[position].toInt() xor 1).toByte()

            assertRefused(forged)
        }
    }

    @Test
    fun refusesAReplayedAReorderedAndAReflectedFrame() {
        val first = referenceCiphertext(patternOf(30))
        val second = referenceCiphertext(patternOf(30), 1uL)
        val replayedKey = transportKey.copyOf()
        val replayed = receivingCipher(key = replayedKey).apply { decrypted(first) }
        val reflectedKey = ByteArray(KEY_LENGTH_BYTES) { 2 }
        val pair = TransportKeys(ByteArray(KEY_LENGTH_BYTES) { 1 }, reflectedKey).takeCiphers()
        val reflected = pair.sendingCipher.encryptFrame(patternOf(30)).withoutLengthPrefix()

        assertRefused(first, replayedKey, replayed)
        assertRefused(second)
        assertRefused(reflected, reflectedKey, pair.receivingCipher)
    }

    @Test
    fun refusesARangeOutsideTheArrayAndLeavesTheCipherUsable() {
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
