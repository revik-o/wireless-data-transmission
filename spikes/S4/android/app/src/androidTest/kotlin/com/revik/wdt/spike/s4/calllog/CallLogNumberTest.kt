package com.revik.wdt.spike.s4.calllog

import com.revik.wdt.spike.s4.support.CallScenarioRule
import com.revik.wdt.spike.s4.support.CallSimulator
import com.revik.wdt.spike.s4.support.HeldPermissions
import com.revik.wdt.spike.s4.support.MeasuredOnApiLevels
import com.revik.wdt.spike.s4.support.RingingNumberAssertions
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import kotlin.test.assertTrue

class CallLogNumberTest {
    @get:Rule
    val scenario = CallScenarioRule()

    @Before
    fun checkPermissions() {
        assertTrue(HeldPermissions.isHeld(HeldPermissions.READ_PHONE_STATE))
        assertTrue(HeldPermissions.isHeld(HeldPermissions.READ_CALL_LOG))
    }

    @Test
    fun callStateAndNumberWithReadPhoneStateAndReadCallLog() {
        scenario.session.start()
        scenario.lifecycle.runRingAnswerHangUp()
        scenario.session.logObservations("calllog")
        RingingNumberAssertions.assertEveryRegisteredSourceSawTheWholeCall()
        val number = CallSimulator.CALLER_NUMBER
        val broadcastNumbers = MeasuredOnApiLevels(listOf(number), listOf(number), listOf(null, number)).current()
        RingingNumberAssertions.assertRingingNumbers(number, broadcastNumbers)
    }
}
