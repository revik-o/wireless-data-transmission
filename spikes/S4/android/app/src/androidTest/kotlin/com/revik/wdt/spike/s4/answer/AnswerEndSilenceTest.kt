package com.revik.wdt.spike.s4.answer

import android.os.Build
import com.revik.wdt.spike.s4.control.CommandOutcome
import com.revik.wdt.spike.s4.control.TelecomCommands
import com.revik.wdt.spike.s4.observation.CallObservationLog
import com.revik.wdt.spike.s4.observation.CallObservationSource
import com.revik.wdt.spike.s4.observation.CallState
import com.revik.wdt.spike.s4.support.CallScenarioRule
import com.revik.wdt.spike.s4.support.CallSimulator
import com.revik.wdt.spike.s4.support.HeldPermissions
import com.revik.wdt.spike.s4.support.MeasuredOnApiLevels
import com.revik.wdt.spike.s4.support.ObservationQueries
import com.revik.wdt.spike.s4.support.OutcomeAssertions
import com.revik.wdt.spike.s4.support.ProbeLog
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class AnswerEndSilenceTest {
    @get:Rule
    val scenario = CallScenarioRule()

    private val commands = TelecomCommands(scenario.context)

    @Before
    fun prepare() {
        val isHeld = HeldPermissions.isHeld(HeldPermissions.ANSWER_PHONE_CALLS)
        ProbeLog.line("answer holds ANSWER_PHONE_CALLS $isHeld on api ${Build.VERSION.SDK_INT}")
        assertEquals(Build.VERSION.SDK_INT >= Build.VERSION_CODES.O, isHeld)
        scenario.session.start()
    }

    @Test
    fun acceptRingingCallAnswersOnApi26AndLaterOnly() {
        ring()
        val isSupported = MeasuredOnApiLevels(false, true, true).current()
        val outcome = runCommand("acceptRingingCall", if (isSupported) CallState.OFFHOOK else null) { commands.acceptRingingCall() }
        if (isSupported) {
            OutcomeAssertions.assertReturned(outcome, "void")
            assertEquals(listOf(CallState.IDLE, CallState.RINGING, CallState.OFFHOOK), listenerStates())
        } else {
            OutcomeAssertions.assertNotAvailable(outcome)
            assertEquals(RINGING_ONLY, listenerStates())
        }
    }

    @Test
    fun endCallDeclinesTheRingingCallOnApi37OnlyAmongTheMeasuredLevels() {
        ring()
        val isSupported = MeasuredOnApiLevels(false, false, true).current()
        val outcome = runCommand("endCall while ringing", if (isSupported) CallState.IDLE else null) { commands.endCall() }
        if (isSupported) {
            OutcomeAssertions.assertReturned(outcome, "true")
            assertEquals(listOf(CallState.IDLE, CallState.RINGING, CallState.IDLE), listenerStates())
        } else {
            OutcomeAssertions.assertNotAvailable(outcome)
            assertEquals(RINGING_ONLY, listenerStates())
        }
    }

    @Test
    fun endCallHangsUpTheActiveCallOnApi37OnlyAmongTheMeasuredLevels() {
        ring()
        scenario.simulator.acceptOnPhone()
        assertTrue(scenario.lifecycle.awaitAnyState(CallState.OFFHOOK), "the call did not become active")
        val isSupported = MeasuredOnApiLevels(false, false, true).current()
        val outcome = runCommand("endCall while active", if (isSupported) CallState.IDLE else null) { commands.endCall() }
        if (isSupported) {
            OutcomeAssertions.assertReturned(outcome, "true")
            assertEquals(listOf(CallState.IDLE, CallState.RINGING, CallState.OFFHOOK, CallState.IDLE), listenerStates())
        } else {
            OutcomeAssertions.assertNotAvailable(outcome)
            assertEquals(listOf(CallState.IDLE, CallState.RINGING, CallState.OFFHOOK), listenerStates())
        }
    }

    @Test
    fun silenceRingerIsRefusedForAnApplicationThatIsNotTheDefaultDialer() {
        ring()
        val outcome = runCommand("silenceRinger", null) { commands.silenceRinger() }
        if (MeasuredOnApiLevels(false, true, true).current()) {
            OutcomeAssertions.assertDeniedFor(outcome, "android.permission.MODIFY_PHONE_STATE")
        } else {
            OutcomeAssertions.assertNotAvailable(outcome)
        }
        assertEquals(RINGING_ONLY, listenerStates())
    }

    private fun ring() {
        scenario.simulator.incomingCall()
        assertTrue(scenario.lifecycle.awaitAnyState(CallState.RINGING), "the call did not ring")
    }

    private fun runCommand(
        name: String,
        expectedStateAfterCommand: CallState?,
        command: () -> CommandOutcome,
    ): CommandOutcome {
        val observationCountBeforeCommand = CallObservationLog.observationsSnapshot().size
        val outcome = command()
        if (expectedStateAfterCommand == null) {
            Thread.sleep(CallSimulator.NEGATIVE_WINDOW_MILLISECONDS)
        } else {
            assertTrue(
                scenario.lifecycle.awaitStateFrom(
                    CallObservationSource.PHONE_STATE_LISTENER,
                    expectedStateAfterCommand,
                    observationCountBeforeCommand,
                ),
                "$name did not lead to $expectedStateAfterCommand",
            )
        }
        ProbeLog.line("answer $name -> ${outcome.describe()}")
        scenario.session.logObservations("answer $name")
        return outcome
    }

    private fun listenerStates(): List<CallState> = ObservationQueries.statesOf(CallObservationSource.PHONE_STATE_LISTENER)

    companion object {
        private val RINGING_ONLY = listOf(CallState.IDLE, CallState.RINGING)
    }
}
