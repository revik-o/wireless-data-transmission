package com.revik.wdt.spike.s4.sms

import android.app.Activity
import androidx.test.platform.app.InstrumentationRegistry
import com.revik.wdt.spike.s4.support.EmulatorConsole
import com.revik.wdt.spike.s4.support.HeldPermissions
import com.revik.wdt.spike.s4.support.ProbeLog
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class SmsReplyTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test
    fun smsSentByANonDefaultApplicationIsAcceptedByTheEmulatorModem() {
        assertTrue(HeldPermissions.isHeld(HeldPermissions.SEND_SMS))
        val destination = EmulatorConsole.port().toString()
        val outcome = SmsReplySender(context).sendAndAwaitReport(destination, MESSAGE_TEXT, REPORT_TIMEOUT_MILLISECONDS)
        ProbeLog.line("sms send report $outcome")
        assertEquals(SmsReplyOutcome.Reported(Activity.RESULT_OK), outcome)
    }

    companion object {
        private const val MESSAGE_TEXT = "WDT spike S4 reply"
        private const val REPORT_TIMEOUT_MILLISECONDS = 15000L
    }
}
