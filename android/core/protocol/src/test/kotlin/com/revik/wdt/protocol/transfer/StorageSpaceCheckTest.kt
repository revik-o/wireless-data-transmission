package com.revik.wdt.protocol.transfer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class StorageSpaceCheckTest {
    @Test
    fun `needs the expected bytes and the reserve`() {
        val exactlyEnough = check(1_000, 1_000 + RESERVE_BYTES)
        val oneByteShort = check(1_000, 999 + RESERVE_BYTES)

        assertEquals(verdict(1_000 + RESERVE_BYTES, 1_000 + RESERVE_BYTES, true), verdictOf(exactlyEnough))
        assertEquals(verdict(1_000 + RESERVE_BYTES, 999 + RESERVE_BYTES, false), verdictOf(oneByteShort))
    }

    @Test
    fun `caps both sides at two to the fifty third minus one before the comparison`() {
        val justBelow = check(LARGEST_AMOUNT - RESERVE_BYTES - 1, LARGEST_AMOUNT + 1)
        val atTheCap = check(LARGEST_AMOUNT - RESERVE_BYTES, LARGEST_AMOUNT)
        val pastTheCap = check(LARGEST_AMOUNT - RESERVE_BYTES + 1, LARGEST_AMOUNT)
        val overflowing = check(Long.MAX_VALUE, Long.MAX_VALUE)
        val oneByteShort = check(Long.MAX_VALUE, LARGEST_AMOUNT - 1)

        assertEquals(verdict(LARGEST_AMOUNT - 1, LARGEST_AMOUNT, true), verdictOf(justBelow))
        assertEquals(verdict(LARGEST_AMOUNT, LARGEST_AMOUNT, true), verdictOf(atTheCap))
        assertEquals(verdict(LARGEST_AMOUNT, LARGEST_AMOUNT, true), verdictOf(pastTheCap))
        assertEquals(verdict(LARGEST_AMOUNT, LARGEST_AMOUNT, true), verdictOf(overflowing))
        assertEquals(verdict(LARGEST_AMOUNT, LARGEST_AMOUNT - 1, false), verdictOf(oneByteShort))
    }

    @Test
    fun `refuses a negative or a missing amount`() {
        assertFailsWith<IllegalArgumentException> { check(-1, 0) }
        assertFailsWith<IllegalArgumentException> { check(0, -1) }
        assertFailsWith<IllegalArgumentException> { StorageSpaceCheck.builder().expectedBytes(1).build() }
        assertFailsWith<IllegalArgumentException> { StorageSpaceCheck.builder().freeBytes(1).build() }
    }

    private fun check(
        expectedBytes: Long,
        freeBytes: Long,
    ) = StorageSpaceCheck
        .builder()
        .expectedBytes(expectedBytes)
        .freeBytes(freeBytes)
        .build()

    private fun verdict(
        requiredBytes: Long,
        availableBytes: Long,
        isSufficient: Boolean,
    ) = Triple(requiredBytes, availableBytes, isSufficient)

    private fun verdictOf(check: StorageSpaceCheck) =
        verdict(check.requiredBytes, check.availableBytes, check.isSufficient)

    private companion object {
        const val LARGEST_AMOUNT = 9_007_199_254_740_991L
        const val RESERVE_BYTES = 134_217_728L
    }
}
