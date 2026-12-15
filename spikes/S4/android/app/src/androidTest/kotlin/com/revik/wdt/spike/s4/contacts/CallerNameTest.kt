package com.revik.wdt.spike.s4.contacts

import com.revik.wdt.spike.s4.observation.CallObservationLog
import com.revik.wdt.spike.s4.observation.CallObservationSource
import com.revik.wdt.spike.s4.observation.CallState
import com.revik.wdt.spike.s4.support.CallScenarioRule
import com.revik.wdt.spike.s4.support.CallSimulator
import com.revik.wdt.spike.s4.support.ContactFixture
import com.revik.wdt.spike.s4.support.HeldPermissions
import com.revik.wdt.spike.s4.support.Polling
import com.revik.wdt.spike.s4.support.ProbeLog
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class CallerNameTest {
    @get:Rule
    val scenario = CallScenarioRule()

    private val context = scenario.context
    private val fixture = ContactFixture(context)

    @Before
    fun insertContact() {
        assertTrue(HeldPermissions.isHeld(HeldPermissions.READ_CONTACTS))
        fixture.insert(CONTACT_NAME, CallSimulator.CALLER_NUMBER)
    }

    @After
    fun deleteContact() {
        fixture.delete()
    }

    @Test
    fun callerNameAndPhotoAreResolvedFromTheNumberOfTheRingingCall() {
        scenario.session.start()
        scenario.lifecycle.runRingAnswerHangUp()
        val ringing =
            CallObservationLog.observationsSnapshot().first { observation ->
                observation.source == CallObservationSource.PHONE_STATE_LISTENER && observation.state == CallState.RINGING
            }
        val number = assertNotNull(ringing.number)
        val outcome = awaitFound(number)
        ProbeLog.line("contacts lookup of $number -> $outcome")
        assertEquals(CONTACT_NAME, outcome.displayName)
        assertTrue(outcome.photoByteCount > 0, "photo thumbnail is empty")
    }

    @Test
    fun unknownNumberIsNotFound() {
        val outcome = CallerNameLookup(context).lookup(UNKNOWN_NUMBER)
        ProbeLog.line("contacts lookup of unknown number -> $outcome")
        assertEquals(CallerLookupOutcome.NotFound, outcome)
    }

    private fun awaitFound(number: String): CallerLookupOutcome.Found {
        val lookup = CallerNameLookup(context)
        var outcome = lookup.lookup(number)
        Polling.until(PHOTO_TIMEOUT_MILLISECONDS) {
            outcome = lookup.lookup(number)
            val found = outcome as? CallerLookupOutcome.Found
            found != null && found.photoByteCount > 0
        }
        return outcome as CallerLookupOutcome.Found
    }

    companion object {
        private const val CONTACT_NAME = "Spike Contact"
        private const val UNKNOWN_NUMBER = "+15555559999"
        private const val PHOTO_TIMEOUT_MILLISECONDS = 5000L
    }
}
