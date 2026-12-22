package com.revik.wdt.uilegacy

import android.content.Context
import android.view.ContextThemeWrapper
import android.view.LayoutInflater
import android.widget.TextView
import androidx.test.core.app.ApplicationProvider
import com.revik.wdt.localization.UserTextResolver
import com.revik.wdt.presentation.home.HomeViewState
import com.revik.wdt.presentation.text.UserText
import com.revik.wdt.session.SessionStatus
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.test.Test
import kotlin.test.assertEquals

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class HomeViewRendererTest {
    private val context = ContextThemeWrapper(ApplicationProvider.getApplicationContext<Context>(), R.style.Theme_Wdt)
    private val homeView = LayoutInflater.from(context).inflate(R.layout.view_home, null)

    @Test
    fun `renders the resolved title and session status into the home view`() {
        val homeViewState = HomeViewState(UserText.HomePlaceholder, UserText.SessionStatusLabel(SessionStatus.Idle))

        HomeViewRenderer(homeView, UserTextResolver(context)).render(homeViewState)

        assertEquals(
            "Nearby devices will appear here",
            homeView.findViewById<TextView>(R.id.home_title).text.toString(),
        )
        assertEquals("Session idle", homeView.findViewById<TextView>(R.id.home_session_status).text.toString())
    }
}
