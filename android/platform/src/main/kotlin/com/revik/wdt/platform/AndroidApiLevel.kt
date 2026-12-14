package com.revik.wdt.platform

import android.os.Build

class AndroidApiLevel(
    private val currentLevel: Int = Build.VERSION.SDK_INT,
) {
    fun isAtLeast(requiredLevel: Int): Boolean = currentLevel >= requiredLevel
}
