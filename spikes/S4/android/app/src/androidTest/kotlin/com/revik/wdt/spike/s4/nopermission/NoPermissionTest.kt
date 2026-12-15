package com.revik.wdt.spike.s4.nopermission

import android.os.Build
import com.revik.wdt.spike.s4.contacts.CallerLookupOutcome
import com.revik.wdt.spike.s4.contacts.CallerNameLookup
import com.revik.wdt.spike.s4.control.TelecomCommands
import com.revik.wdt.spike.s4.observation.CallObservationLog
import com.revik.wdt.spike.s4.observation.CallObservationSource
import com.revik.wdt.spike.s4.observation.CallState
import com.revik.wdt.spike.s4.sms.SmsReplyOutcome
import com.revik.wdt.spike.s4.sms.SmsReplySender
import com.revik.wdt.spike.s4.support.CallScenarioRule
import com.revik.wdt.spike.s4.support.CallSimulator
import com.revik.wdt.spike.s4.support.EmulatorConsole
import com.revik.wdt.spike.s4.support.HeldPermissions
import com.revik.wdt.spike.s4.support.MeasuredOnApiLevels
import com.revik.wdt.spike.s4.support.ObservationQueries
import com.revik.wdt.spike.s4.support.OutcomeAssertions
import com.revik.wdt.spike.s4.support.ProbeLog
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class NoPermissionTest {
    @get:Rule
    val scenario = CallScenarioRule()

    private val context = scenario.context
    private val simulator = scenario.simulator
    private val session = scenario.session

    @Before
    fun checkPermissions() {
        assertFalse(HeldPermissions.isHeld(HeldPermissions.READ_PHONE_STATE))
        assertFalse(HeldPermissions.isHeld(HeldPermissions.READ_CALL_LOG))
    }

    @Test
    fun callStateWithoutAnyPermission() {
        val registrations = session.start()
        simulator.incomingCall()
        Thread.sleep(CallSimulator.NEGATIVE_WINDOW_MILLISECONDS)
        simulator.acceptOnPhone()
        Thread.sleep(CallSimulator.NEGATIVE_WINDOW_MILLISECONDS)
        simulator.cancel()
        Thread.sleep(CallSimulator.NEGATIVE_WINDOW_MILLISECONDS)
        session.logObservations("none")
        val listenerRegistrationIsDenied = registrations.getValue(CallObservationSource.PHONE_STATE_LISTENER).startsWith("SecurityException")
        assertEquals(MeasuredOnApiLevels(true, false, true).current(), listenerRegistrationIsDenied)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            assertTrue(registrations.getValue(CallObservationSource.TELEPHONY_CALLBACK).startsWith("SecurityException"))
        }
        val listenerStates = MeasuredOnApiLevels(emptyList(), LISTENER_STATES_WITHOUT_NUMBER, emptyList()).current()
        assertEquals(listenerStates, ObservationQueries.statesOf(CallObservationSource.PHONE_STATE_LISTENER))
        assertTrue(CallObservationLog.observationsSnapshot().all { observation -> observation.number.isNullOrEmpty() })
        assertTrue(ObservationQueries.from(CallObservationSource.PHONE_STATE_BROADCAST).isEmpty())
        assertTrue(ObservationQueries.from(CallObservationSource.TELEPHONY_CALLBACK).isEmpty())
    }

    @Test
    fun commandsLookupAndSmsAreRefusedWithoutPermissions() {
        val commands = TelecomCommands(context)
        simulator.incomingCall()
        Thread.sleep(CallSimulator.NEGATIVE_WINDOW_MILLISECONDS)
        val accept = commands.acceptRingingCall()
        val end = commands.endCall()
        val silence = commands.silenceRinger()
        val lookup = CallerNameLookup(context).lookup(CallSimulator.CALLER_NUMBER)
        val smsOutcome = SmsReplySender(context).sendAndAwaitReport(EmulatorConsole.port().toString(), "spike", SMS_TIMEOUT_MILLISECONDS)
        ProbeLog.line("none acceptRingingCall ${accept.describe()}")
        ProbeLog.line("none endCall ${end.describe()}")
        ProbeLog.line("none silenceRinger ${silence.describe()}")
        ProbeLog.line("none lookup $lookup")
        ProbeLog.line("none sms $smsOutcome")
        if (MeasuredOnApiLevels(false, true, true).current()) {
            OutcomeAssertions.assertDeniedFor(accept, HeldPermissions.ANSWER_PHONE_CALLS)
        } else {
            OutcomeAssertions.assertNotAvailable(accept)
        }
        if (MeasuredOnApiLevels(false, false, true).current()) {
            OutcomeAssertions.assertDeniedFor(end, HeldPermissions.ANSWER_PHONE_CALLS)
        } else {
            OutcomeAssertions.assertNotAvailable(end)
        }
        if (MeasuredOnApiLevels(false, true, true).current()) {
            OutcomeAssertions.assertDeniedFor(silence, "android.permission.MODIFY_PHONE_STATE")
        } else {
            OutcomeAssertions.assertNotAvailable(silence)
        }
        assertTrue(lookup is CallerLookupOutcome.Failed && lookup.exceptionClassName == "java.lang.SecurityException")
        assertTrue(smsOutcome is SmsReplyOutcome.Threw && smsOutcome.exceptionClassName == "java.lang.SecurityException")
    }

    companion object {
        private const val SMS_TIMEOUT_MILLISECONDS = 5000L
        private val LISTENER_STATES_WITHOUT_NUMBER =
            listOf(CallState.IDLE, CallState.RINGING, CallState.OFFHOOK, CallState.IDLE)
    }
}
