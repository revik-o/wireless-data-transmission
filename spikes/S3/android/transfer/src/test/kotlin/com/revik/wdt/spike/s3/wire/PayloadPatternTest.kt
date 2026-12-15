package com.revik.wdt.spike.s3.wire

import org.bouncycastle.crypto.digests.Blake3Digest
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals

class PayloadPatternTest {
    @Test
    fun followsTheContractFormula() {
        assertEquals(7, PayloadPattern.payloadByte(0).toInt() and 0xFF)
        assertEquals(38, PayloadPattern.payloadByte(1).toInt() and 0xFF)
        assertEquals(7, PayloadPattern.payloadByte(251).toInt() and 0xFF)
        assertEquals(((250L * 31 + 7) % 251).toInt(), PayloadPattern.payloadByte(250).toInt() and 0xFF)
    }

    @Test
    fun fillsAtAnyOffsetLikeTheFormula() {
        val pattern = PayloadPattern()
        val offset = 123_456_789L
        val destination = ByteArray(200_000)

        pattern.fill(offset, destination, destination.size)

        destination.forEachIndexed { index, value ->
            assertEquals(PayloadPattern.payloadByte(offset + index), value)
        }
    }

    @Test
    fun digestsTheSameBytesAsAFullFill() {
        val pattern = PayloadPattern()
        val total = 3L * 1024 * 1024 + 17
        val everything = ByteArray(total.toInt())
        pattern.fill(0, everything, everything.size)
        val digest = Blake3Digest()
        digest.update(everything, 0, everything.size)
        val direct = ByteArray(32)
        digest.doFinal(direct, 0)

        assertContentEquals(direct, pattern.expectedDigest(total))
    }
}
