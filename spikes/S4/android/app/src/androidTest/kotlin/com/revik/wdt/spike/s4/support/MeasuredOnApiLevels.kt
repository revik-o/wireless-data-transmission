package com.revik.wdt.spike.s4.support

import android.os.Build

class MeasuredOnApiLevels<T>(
    private val api19: T,
    private val api26: T,
    private val api37: T,
) {
    fun current(): T =
        when (Build.VERSION.SDK_INT) {
            API_19 -> api19
            API_26 -> api26
            API_37 -> api37
            else -> throw IllegalStateException("not measured on API ${Build.VERSION.SDK_INT}")
        }

    companion object {
        private const val API_19 = 19
        private const val API_26 = 26
        private const val API_37 = 37
    }
}
