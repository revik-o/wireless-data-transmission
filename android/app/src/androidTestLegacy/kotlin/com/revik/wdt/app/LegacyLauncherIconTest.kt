package com.revik.wdt.app

import android.content.Context
import android.graphics.drawable.BitmapDrawable
import androidx.core.content.ContextCompat
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LegacyLauncherIconTest {
    private val targetContext: Context = InstrumentationRegistry.getInstrumentation().targetContext

    private fun expectedBitmapSizePixels(): Int {
        val densityDotsPerInch = targetContext.resources.displayMetrics.densityDpi
        val densityScale = densityDotsPerInch / BASELINE_DENSITY_DOTS_PER_INCH
        return Math.round(LAUNCHER_ICON_SIZE_DENSITY_INDEPENDENT_PIXELS * densityScale)
    }

    private fun assertLoadsAsBitmapOfExpectedSize(resourceIdentifier: Int) {
        val drawable = ContextCompat.getDrawable(targetContext, resourceIdentifier)

        assertTrue(drawable is BitmapDrawable)
        val bitmap = (drawable as BitmapDrawable).bitmap
        assertEquals(expectedBitmapSizePixels(), bitmap.width)
        assertEquals(expectedBitmapSizePixels(), bitmap.height)
    }

    @Test
    fun launcherIconLoadsAsABitmapOfTheDensitySize() {
        assertLoadsAsBitmapOfExpectedSize(R.mipmap.launcher_icon)
    }

    @Test
    fun roundLauncherIconLoadsAsABitmapOfTheDensitySize() {
        assertLoadsAsBitmapOfExpectedSize(R.mipmap.launcher_icon_round)
    }

    @Test
    fun applicationDeclaresTheLauncherIcon() {
        val applicationDetails = targetContext.packageManager.getApplicationInfo(targetContext.packageName, 0)

        assertEquals(R.mipmap.launcher_icon, applicationDetails.icon)
    }

    private companion object {
        const val BASELINE_DENSITY_DOTS_PER_INCH = 160f
        const val LAUNCHER_ICON_SIZE_DENSITY_INDEPENDENT_PIXELS = 48
    }
}
