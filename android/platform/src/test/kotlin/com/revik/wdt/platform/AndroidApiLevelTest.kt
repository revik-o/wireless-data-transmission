package com.revik.wdt.platform

import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class AndroidApiLevelTest {
    @Test
    fun `kitkat device is below android 7 and at least android 4 4`() {
        val androidApiLevel = AndroidApiLevel(currentLevel = 19)

        assertTrue(androidApiLevel.isAtLeast(requiredLevel = 19))
        assertFalse(androidApiLevel.isAtLeast(requiredLevel = 24))
    }
}
