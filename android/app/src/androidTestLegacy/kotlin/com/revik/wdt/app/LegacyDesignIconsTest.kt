package com.revik.wdt.app

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.drawable.BitmapDrawable
import android.graphics.drawable.Drawable
import androidx.appcompat.content.res.AppCompatResources
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import com.revik.wdt.designresources.R as DesignResources

@RunWith(AndroidJUnit4::class)
class LegacyDesignIconsTest {
    private val targetContext: Context = InstrumentationRegistry.getInstrumentation().targetContext
    private val iconDrawableFields =
        DesignResources.drawable::class.java.fields.filter { field ->
            field.name.startsWith("icon_")
        }

    private fun renderedPixelCount(drawable: Drawable): Int {
        val bitmap = Bitmap.createBitmap(drawable.intrinsicWidth, drawable.intrinsicHeight, Bitmap.Config.ARGB_8888)
        drawable.setBounds(0, 0, bitmap.width, bitmap.height)
        drawable.draw(Canvas(bitmap))
        val pixels = IntArray(bitmap.width * bitmap.height)
        bitmap.getPixels(pixels, 0, bitmap.width, 0, 0, bitmap.width, bitmap.height)
        return pixels.count { pixel -> Color.alpha(pixel) > 0 }
    }

    @Test
    fun theIconSetIsComplete() {
        assertEquals(EXPECTED_ICON_COUNT, iconDrawableFields.size)
    }

    @Test
    fun everyIconInflatesAsASupportLibraryVectorOfTwentyFourDensityIndependentPixels() {
        val expectedSizePixels = (ICON_SIZE_DENSITY_INDEPENDENT_PIXELS * targetContext.resources.displayMetrics.density)

        iconDrawableFields.forEach { field ->
            val drawable =
                requireNotNull(AppCompatResources.getDrawable(targetContext, field.getInt(null))) {
                    "${field.name} did not inflate"
                }

            assertFalse("${field.name} was turned into a bitmap", drawable is BitmapDrawable)
            assertEquals(field.name, expectedSizePixels, drawable.intrinsicWidth.toFloat(), 1f)
            assertEquals(field.name, expectedSizePixels, drawable.intrinsicHeight.toFloat(), 1f)
        }
    }

    @Test
    fun everyIconPaintsPixelsWhenDrawn() {
        iconDrawableFields.forEach { field ->
            val drawable = requireNotNull(AppCompatResources.getDrawable(targetContext, field.getInt(null)))

            assertTrue("${field.name} paints nothing", renderedPixelCount(drawable) > 0)
        }
    }

    private companion object {
        const val EXPECTED_ICON_COUNT = 75
        const val ICON_SIZE_DENSITY_INDEPENDENT_PIXELS = 24f
    }
}
