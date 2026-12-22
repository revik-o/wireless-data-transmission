package com.revik.wdt.uilegacy

import android.content.Context
import android.graphics.Color
import android.util.TypedValue
import android.view.ContextThemeWrapper
import android.view.LayoutInflater
import android.widget.TextView
import androidx.test.core.app.ApplicationProvider
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.test.Test
import kotlin.test.assertEquals
import com.revik.wdt.designresources.R as DesignResources

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class DesignTokenResourcesTest {
    private val context = ContextThemeWrapper(ApplicationProvider.getApplicationContext<Context>(), R.style.Theme_Wdt)
    private val displayMetrics = context.resources.displayMetrics

    private fun scaledPixels(scaledIndependentPixels: Float) =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, scaledIndependentPixels, displayMetrics)

    private fun densityIndependentPixels(density: Float) =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, density, displayMetrics)

    @Test
    fun `colors are the dark theme tokens with the alpha byte first`() {
        assertEquals(Color.rgb(13, 13, 15), context.getColor(DesignResources.color.color_background_canvas))
        assertEquals(Color.argb(168, 0, 0, 0), context.getColor(DesignResources.color.color_background_scrim))
    }

    @Test
    fun `dimensions are the layout tokens`() {
        assertEquals(densityIndependentPixels(8f), context.resources.getDimension(R.dimen.space_8))
        assertEquals(densityIndependentPixels(16f), context.resources.getDimension(R.dimen.screen_padding_phone))
        assertEquals(scaledPixels(20f), context.resources.getDimension(R.dimen.typography_title_large_font_size))
        assertEquals(scaledPixels(28f), context.resources.getDimension(R.dimen.typography_title_large_line_height))
    }

    @Test
    fun `the theme paints the window with the canvas color`() {
        val windowBackground = TypedValue()

        context.theme.resolveAttribute(android.R.attr.windowBackground, windowBackground, true)

        assertEquals(context.getColor(DesignResources.color.color_background_canvas), windowBackground.data)
    }

    @Test
    fun `the home view uses the title and body text appearances of the tokens`() {
        val homeView = LayoutInflater.from(context).inflate(R.layout.view_home, null)

        assertEquals(
            scaledPixels(20f),
            homeView.findViewById<TextView>(R.id.home_title).textSize,
        )
        assertEquals(
            scaledPixels(14f),
            homeView.findViewById<TextView>(R.id.home_session_status).textSize,
        )
        assertEquals(
            context.getColor(DesignResources.color.color_text_primary),
            homeView.findViewById<TextView>(R.id.home_title).currentTextColor,
        )
    }
}
