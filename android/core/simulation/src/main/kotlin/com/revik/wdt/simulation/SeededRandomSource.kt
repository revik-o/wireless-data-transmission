package com.revik.wdt.simulation

import kotlin.random.Random

class SeededRandomSource(
    val seed: Long,
) {
    private val random = Random(seed)

    fun nextInt(untilExclusive: Int): Int = random.nextInt(untilExclusive)
}
