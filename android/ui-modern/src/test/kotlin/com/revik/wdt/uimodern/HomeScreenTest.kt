package com.revik.wdt.uimodern

import android.content.Context
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.test.core.app.ApplicationProvider
import com.revik.wdt.localization.UserTextResolver
import com.revik.wdt.presentation.home.HomeViewState
import com.revik.wdt.presentation.text.UserText
import com.revik.wdt.session.SessionStatus
import org.junit.Rule
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.test.Test

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class HomeScreenTest {
    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun `shows the resolved title and session status`() {
        val userTextResolver = UserTextResolver(ApplicationProvider.getApplicationContext<Context>())
        val homeViewState = HomeViewState(UserText.HomePlaceholder, UserText.SessionStatusLabel(SessionStatus.Idle))

        composeTestRule.setContent { WdtTheme { HomeScreen(homeViewState, userTextResolver) } }

        composeTestRule.onNodeWithText("Nearby devices will appear here").assertIsDisplayed()
        composeTestRule.onNodeWithText("Session idle").assertIsDisplayed()
    }
}
