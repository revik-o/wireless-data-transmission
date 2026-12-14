package com.revik.wdt.app

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.session.SessionStatus
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ModernLauncherSmokeTest {
    @get:Rule
    val composeTestRule = createAndroidComposeRule<LauncherActivity>()

    @Test
    fun launcherActivityShowsTheLocalizedPlaceholderText() {
        val targetContext = InstrumentationRegistry.getInstrumentation().targetContext
        val expectedTitle = targetContext.getString(com.revik.wdt.localization.R.string.placeholder_home)
        val expectedSessionStatus = targetContext.getString(com.revik.wdt.localization.R.string.session_status_idle)

        composeTestRule.onNodeWithText(expectedTitle).assertIsDisplayed()
        composeTestRule.onNodeWithText(expectedSessionStatus).assertIsDisplayed()
    }

    @Test
    fun renderedSessionStatusFollowsTheReportedStatus() {
        val targetContext = InstrumentationRegistry.getInstrumentation().targetContext
        val currentSessionStatus =
            (targetContext.applicationContext as WdtApplication).applicationGraph.currentSessionStatus
        val expectedSessionStatus =
            targetContext.getString(com.revik.wdt.localization.R.string.session_status_connecting, "Laptop")

        try {
            composeTestRule.runOnIdle { currentSessionStatus.report(SessionStatus.Connecting(peerName = "Laptop")) }

            composeTestRule.onNodeWithText(expectedSessionStatus).assertIsDisplayed()
        } finally {
            currentSessionStatus.report(SessionStatus.Idle)
        }
    }
}
