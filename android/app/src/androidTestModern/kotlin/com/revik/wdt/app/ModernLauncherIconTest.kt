package com.revik.wdt.app

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.drawable.AdaptiveIconDrawable
import android.graphics.drawable.Drawable
import androidx.core.content.ContextCompat
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ModernLauncherIconTest {
    private val targetContext: Context = InstrumentationRegistry.getInstrumentation().targetContext

    private fun adaptiveIcon(resourceIdentifier: Int): AdaptiveIconDrawable {
        val drawable = ContextCompat.getDrawable(targetContext, resourceIdentifier)

        assertTrue(drawable is AdaptiveIconDrawable)
        return drawable as AdaptiveIconDrawable
    }

    private fun paintedPixelCount(drawable: Drawable): Int {
        val bitmap = Bitmap.createBitmap(RENDER_SIZE_PIXELS, RENDER_SIZE_PIXELS, Bitmap.Config.ARGB_8888)
        drawable.setBounds(0, 0, RENDER_SIZE_PIXELS, RENDER_SIZE_PIXELS)
        drawable.draw(Canvas(bitmap))
        val pixels = IntArray(RENDER_SIZE_PIXELS * RENDER_SIZE_PIXELS)
        bitmap.getPixels(pixels, 0, RENDER_SIZE_PIXELS, 0, 0, RENDER_SIZE_PIXELS, RENDER_SIZE_PIXELS)
        return pixels.count { pixel -> Color.alpha(pixel) > 0 }
    }

    private fun assertHasAllLayers(resourceIdentifier: Int) {
        val icon = adaptiveIcon(resourceIdentifier)

        assertNotNull(icon.foreground)
        assertNotNull(icon.background)
        assertNotNull(icon.monochrome)
        assertTrue(paintedPixelCount(requireNotNull(icon.foreground)) > 0)
        assertTrue(paintedPixelCount(requireNotNull(icon.monochrome)) > 0)
    }

    @Test
    fun launcherIconIsAnAdaptiveIconWithForegroundBackgroundAndMonochromeLayers() {
        assertHasAllLayers(R.mipmap.launcher_icon)
    }

    @Test
    fun roundLauncherIconIsAnAdaptiveIconWithForegroundBackgroundAndMonochromeLayers() {
        assertHasAllLayers(R.mipmap.launcher_icon_round)
    }

    @Test
    fun applicationDeclaresTheLauncherIcon() {
        val applicationDetails = targetContext.packageManager.getApplicationInfo(targetContext.packageName, 0)

        assertEquals(R.mipmap.launcher_icon, applicationDetails.icon)
    }

    private companion object {
        const val RENDER_SIZE_PIXELS = 216
    }
}
