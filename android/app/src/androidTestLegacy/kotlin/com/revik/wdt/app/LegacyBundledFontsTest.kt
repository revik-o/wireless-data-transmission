package com.revik.wdt.app

import android.content.Context
import android.graphics.Typeface
import android.view.ContextThemeWrapper
import android.widget.TextView
import androidx.appcompat.widget.AppCompatTextView
import androidx.core.content.res.ResourcesCompat
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.uilegacy.R
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith
import com.revik.wdt.designresources.R as DesignResources

@RunWith(AndroidJUnit4::class)
class LegacyBundledFontsTest {
    private val targetContext: Context = InstrumentationRegistry.getInstrumentation().targetContext
    private val themedContext = ContextThemeWrapper(targetContext, R.style.Theme_Wdt)

    private fun textViewWithAppearance(appearance: Int): AppCompatTextView {
        val textView = AppCompatTextView(themedContext)
        textView.setTextAppearance(themedContext, appearance)
        return textView
    }

    @Test
    fun theTitleAppearanceRendersInTheBundledInterSemiBoldFile() {
        val expectedTypeface = ResourcesCompat.getFont(themedContext, DesignResources.font.inter_semibold)

        val titleView = textViewWithAppearance(R.style.TextAppearance_Wdt_TitleLarge)

        assertNotNull(expectedTypeface)
        assertEquals(expectedTypeface, titleView.typeface)
        assertNotEquals(Typeface.DEFAULT, titleView.typeface)
    }

    @Test
    fun theBodyAppearanceRendersInTheBundledInterRegularFile() {
        val expectedTypeface = ResourcesCompat.getFont(themedContext, DesignResources.font.inter_regular)

        val bodyView = textViewWithAppearance(R.style.TextAppearance_Wdt_BodyMedium)

        assertEquals(expectedTypeface, bodyView.typeface)
    }

    @Test
    fun theMonospaceAppearanceRendersInTheBundledJetBrainsMonoFile() {
        val expectedTypeface = ResourcesCompat.getFont(themedContext, DesignResources.font.jetbrains_mono_medium)

        val monospaceView = textViewWithAppearance(R.style.TextAppearance_Wdt_MonoSmall)

        assertEquals(expectedTypeface, monospaceView.typeface)
    }

    @Test
    fun theLauncherActivityShowsTheTitleInInterSemiBoldAndTheStatusInInterRegular() {
        val titleTypeface = ResourcesCompat.getFont(themedContext, DesignResources.font.inter_semibold)
        val statusTypeface = ResourcesCompat.getFont(themedContext, DesignResources.font.inter_regular)

        ActivityScenario.launch(LauncherActivity::class.java).use { scenario ->
            scenario.onActivity { launcherActivity ->
                assertEquals(titleTypeface, launcherActivity.findViewById<TextView>(R.id.home_title).typeface)
                assertEquals(
                    statusTypeface,
                    launcherActivity.findViewById<TextView>(R.id.home_session_status).typeface,
                )
            }
        }
    }

    @Test
    fun theBundledFontMeasuresTextDifferentlyFromTheSystemFontIncludingCyrillic() {
        val sampleText = "Wireless Data Transmission Передача даних"
        val titleView = textViewWithAppearance(R.style.TextAppearance_Wdt_TitleLarge)
        val bundledWidth = titleView.paint.measureText(sampleText)
        titleView.typeface = Typeface.DEFAULT
        val systemWidth = titleView.paint.measureText(sampleText)

        assertNotEquals(systemWidth, bundledWidth, MINIMUM_WIDTH_DIFFERENCE)
    }

    private companion object {
        const val MINIMUM_WIDTH_DIFFERENCE = 0.5f
    }
}
