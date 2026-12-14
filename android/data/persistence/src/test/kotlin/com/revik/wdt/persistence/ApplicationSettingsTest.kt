package com.revik.wdt.persistence

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class ApplicationSettingsTest {
    private val sharedPreferences =
        ApplicationProvider
            .getApplicationContext<Context>()
            .getSharedPreferences("settings-test", Context.MODE_PRIVATE)

    @Test
    fun `device name is empty before any value is stored`() {
        assertNull(ApplicationSettings(sharedPreferences).deviceName)
    }

    @Test
    fun `stored device name is read back by a new instance`() {
        ApplicationSettings(sharedPreferences).deviceName = "Pixel"

        assertEquals("Pixel", ApplicationSettings(sharedPreferences).deviceName)
    }
}
