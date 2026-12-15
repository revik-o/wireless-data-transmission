package com.revik.wdt.spike.s4.phonestate

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import com.revik.wdt.spike.s4.screen.ForegroundProbeActivity
import com.revik.wdt.spike.s4.support.CallScenarioRule
import com.revik.wdt.spike.s4.support.CallSimulator
import com.revik.wdt.spike.s4.support.HeldPermissions
import com.revik.wdt.spike.s4.support.MeasuredOnApiLevels
import com.revik.wdt.spike.s4.support.Polling
import com.revik.wdt.spike.s4.support.ProbeLog
import com.revik.wdt.spike.s4.support.RingingNumberAssertions
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class PhoneStateOnlyTest {
    @get:Rule
    val scenario = CallScenarioRule()

    private val context = scenario.context

    @Before
    fun checkPermissions() {
        assertTrue(HeldPermissions.isHeld(HeldPermissions.READ_PHONE_STATE))
        assertFalse(HeldPermissions.isHeld(HeldPermissions.READ_CALL_LOG))
    }

    @Test
    fun callStateAndNumberWithReadPhoneStateOnly() {
        scenario.session.start()
        scenario.lifecycle.runRingAnswerHangUp()
        scenario.session.logObservations("phonestate")
        RingingNumberAssertions.assertEveryRegisteredSourceSawTheWholeCall()
        val number = CallSimulator.CALLER_NUMBER
        val listenerNumber = MeasuredOnApiLevels(number, number, "").current()
        val broadcastNumbers = MeasuredOnApiLevels(listOf(number), listOf(number), listOf(null)).current()
        RingingNumberAssertions.assertRingingNumbers(listenerNumber, broadcastNumbers)
    }

    @Test
    fun observerKeepsReportingFromTheForegroundServiceWhileTheApplicationIsInTheBackground() {
        val activityIntent = Intent(context, ForegroundProbeActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(activityIntent)
        assertTrue(Polling.until(ACTIVITY_TIMEOUT_MILLISECONDS) { processImportance() == IMPORTANCE_FOREGROUND })
        scenario.session.start()
        val homeIntent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(homeIntent)
        val expectedImportance =
            MeasuredOnApiLevels(INSTRUMENTED_PROCESS_STAYS_FOREGROUND, IMPORTANCE_FOREGROUND_SERVICE, IMPORTANCE_FOREGROUND_SERVICE).current()
        assertTrue(
            Polling.until(ACTIVITY_TIMEOUT_MILLISECONDS) { processImportance() == expectedImportance },
            "process importance is ${processImportance()}, expected $expectedImportance",
        )
        ProbeLog.line("background importance after home ${processImportance()}")
        scenario.lifecycle.runRingAnswerHangUp()
        scenario.session.logObservations("background")
        RingingNumberAssertions.assertEveryRegisteredSourceSawTheWholeCall()
    }

    private fun processImportance(): Int {
        val activityManager = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        return activityManager.runningAppProcesses.first { process -> process.processName == context.packageName }.importance
    }

    companion object {
        private const val ACTIVITY_TIMEOUT_MILLISECONDS = 10000L
        private const val IMPORTANCE_FOREGROUND = ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND
        private const val INSTRUMENTED_PROCESS_STAYS_FOREGROUND = IMPORTANCE_FOREGROUND
        private const val IMPORTANCE_FOREGROUND_SERVICE = ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND_SERVICE
    }
}
