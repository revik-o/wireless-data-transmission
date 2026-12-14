package com.revik.wdt.spike.s1.verification

object MedianCalculator {
    fun median(values: List<Double>): Double {
        require(values.isNotEmpty()) { "no values" }
        val sorted = values.sorted()
        val middleIndex = sorted.size / 2
        return if (sorted.size % 2 == 1) sorted[middleIndex] else (sorted[middleIndex - 1] + sorted[middleIndex]) / 2.0
    }
}
