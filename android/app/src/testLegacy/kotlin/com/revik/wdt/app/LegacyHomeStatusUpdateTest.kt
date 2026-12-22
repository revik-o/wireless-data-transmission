package com.revik.wdt.app

import android.os.Looper
import android.widget.TextView
import androidx.test.core.app.ApplicationProvider
import com.revik.wdt.session.SessionStatus
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import kotlin.test.Test
import kotlin.test.assertEquals

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class LegacyHomeStatusUpdateTest {
    private val applicationGraph = ApplicationProvider.getApplicationContext<WdtApplication>().applicationGraph

    @Test
    fun `rendered session status changes after a new status is reported`() {
        val launcherActivity = Robolectric.buildActivity(LauncherActivity::class.java).setup().get()
        val sessionStatusView = launcherActivity.findViewById<TextView>(com.revik.wdt.uilegacy.R.id.home_session_status)
        assertEquals("Session idle", sessionStatusView.text.toString())

        applicationGraph.currentSessionStatus.report(SessionStatus.Connecting(peerName = "Laptop"))
        shadowOf(Looper.getMainLooper()).idle()

        assertEquals("Connecting to Laptop", sessionStatusView.text.toString())
    }
}
