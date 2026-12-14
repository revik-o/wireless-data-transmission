package com.revik.wdt.simulation

import kotlin.test.Test
import kotlin.test.assertEquals

class SeededRandomSourceTest {
    @Test
    fun `same seed produces the same sequence`() {
        val firstSource = SeededRandomSource(seed = 20_261_213L)
        val secondSource = SeededRandomSource(seed = 20_261_213L)

        val firstSequence = List(16) { sequencePosition -> firstSource.nextInt(untilExclusive = 1_000) }
        val secondSequence = List(16) { sequencePosition -> secondSource.nextInt(untilExclusive = 1_000) }

        assertEquals(firstSequence, secondSequence)
    }
}
