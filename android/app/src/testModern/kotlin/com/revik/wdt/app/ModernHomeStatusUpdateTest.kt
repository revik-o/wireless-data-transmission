package com.revik.wdt.app

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.test.core.app.ApplicationProvider
import com.revik.wdt.session.SessionStatus
import org.junit.Rule
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.test.Test

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class ModernHomeStatusUpdateTest {
    @get:Rule
    val composeTestRule = createAndroidComposeRule<LauncherActivity>()

    private val applicationGraph = ApplicationProvider.getApplicationContext<WdtApplication>().applicationGraph

    @Test
    fun `rendered session status changes after a new status is reported`() {
        composeTestRule.onNodeWithText("Session idle").assertIsDisplayed()

        composeTestRule.runOnIdle {
            applicationGraph.currentSessionStatus.report(SessionStatus.Connecting(peerName = "Laptop"))
        }

        composeTestRule.onNodeWithText("Connecting to Laptop").assertIsDisplayed()
    }
}
