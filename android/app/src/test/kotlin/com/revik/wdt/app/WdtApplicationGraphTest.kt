package com.revik.wdt.app

import androidx.test.core.app.ApplicationProvider
import com.revik.wdt.presentation.navigation.Destination
import com.revik.wdt.presentation.text.UserText
import com.revik.wdt.session.SessionStatus
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertSame

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class WdtApplicationGraphTest {
    private val applicationGraph = ApplicationProvider.getApplicationContext<WdtApplication>().applicationGraph

    @Test
    fun `graph injects the members of the launcher activity`() {
        val launcherActivity = Robolectric.buildActivity(LauncherActivity::class.java).get()

        applicationGraph.inject(launcherActivity)

        assertEquals(listOf(Destination.Home), launcherActivity.navigationBackStack.destinations.value)
    }

    @Test
    fun `navigation back stack is shared between injected activities`() {
        val firstActivity = Robolectric.buildActivity(LauncherActivity::class.java).get()
        val secondActivity = Robolectric.buildActivity(LauncherActivity::class.java).get()

        applicationGraph.inject(firstActivity)
        applicationGraph.inject(secondActivity)

        assertSame(firstActivity.navigationBackStack, secondActivity.navigationBackStack)
    }

    @Test
    fun `status reported through the graph reaches the home state holders of every activity`() {
        val firstActivity = Robolectric.buildActivity(LauncherActivity::class.java).get()
        val secondActivity = Robolectric.buildActivity(LauncherActivity::class.java).get()
        applicationGraph.inject(firstActivity)
        applicationGraph.inject(secondActivity)
        val connecting = SessionStatus.Connecting(peerName = "Laptop")

        applicationGraph.currentSessionStatus.report(connecting)

        val expectedSessionStatus = UserText.SessionStatusLabel(connecting)
        assertEquals(expectedSessionStatus, firstActivity.homeStateHolder.initialViewState.sessionStatus)
        assertEquals(expectedSessionStatus, secondActivity.homeStateHolder.initialViewState.sessionStatus)
    }
}
