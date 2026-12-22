package com.revik.wdt.app

import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.protocol.ProtocolVersion
import com.revik.wdt.session.SessionStatus
import com.revik.wdt.session.SessionStatusDescriber
import com.revik.wdt.uilegacy.R
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.system.measureTimeMillis

@RunWith(AndroidJUnit4::class)
class LegacyLauncherSmokeTest {
    @Test
    fun launcherActivityShowsTheLocalizedPlaceholderText() {
        val targetContext = InstrumentationRegistry.getInstrumentation().targetContext
        val expectedTitle = targetContext.getString(com.revik.wdt.localization.R.string.placeholder_home)
        val expectedSessionStatus = targetContext.getString(com.revik.wdt.localization.R.string.session_status_idle)

        ActivityScenario.launch(LauncherActivity::class.java).use { scenario ->
            scenario.onActivity { launcherActivity ->
                assertEquals(expectedTitle, launcherActivity.findViewById<TextView>(R.id.home_title).text.toString())
                assertEquals(
                    expectedSessionStatus,
                    launcherActivity.findViewById<TextView>(R.id.home_session_status).text.toString(),
                )
            }
        }
    }

    @Test
    fun renderedSessionStatusFollowsTheReportedStatusOnThisDevice() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val targetContext = instrumentation.targetContext
        val currentSessionStatus =
            (targetContext.applicationContext as WdtApplication).applicationGraph.currentSessionStatus
        val expectedSessionStatus =
            targetContext.getString(com.revik.wdt.localization.R.string.session_status_connecting, "Laptop")

        ActivityScenario.launch(LauncherActivity::class.java).use { scenario ->
            try {
                scenario.onActivity { launcherActivity ->
                    currentSessionStatus.report(SessionStatus.Connecting(peerName = "Laptop"))
                }
                instrumentation.waitForIdleSync()

                scenario.onActivity { launcherActivity ->
                    assertEquals(
                        expectedSessionStatus,
                        launcherActivity.findViewById<TextView>(R.id.home_session_status).text.toString(),
                    )
                }
            } finally {
                currentSessionStatus.report(SessionStatus.Idle)
            }
        }
    }

    @Test
    fun coreModuleBytecodeWithLambdasSealedClassesAndStringTemplatesRunsOnThisDevice() {
        val sessionStatuses =
            listOf(
                SessionStatus.Idle,
                SessionStatus.Connecting(peerName = "Phone"),
                SessionStatus.Established(peerName = "Laptop", protocolVersion = ProtocolVersion.current),
            )

        val description = SessionStatusDescriber().describeAll(sessionStatuses)

        assertEquals("Session idle; Connecting to Phone; Connected to Laptop with protocol 1", description)
    }

    @Test
    fun closingTheLauncherScenarioDestroysTheActivityWithinFiveSeconds() {
        val scenario = ActivityScenario.launch(LauncherActivity::class.java)

        val closeDurationMilliseconds = measureTimeMillis { scenario.close() }

        assertTrue(
            "closing the scenario took $closeDurationMilliseconds ms",
            closeDurationMilliseconds < MAXIMUM_CLOSE_DURATION_MILLISECONDS,
        )
    }

    private companion object {
        const val MAXIMUM_CLOSE_DURATION_MILLISECONDS = 5_000L
    }
}
