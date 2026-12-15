package com.revik.wdt.spike.s4.support

import android.content.Context
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.rules.ExternalResource

class CallScenarioRule : ExternalResource() {
    val context: Context = InstrumentationRegistry.getInstrumentation().targetContext
    val simulator = CallSimulator()
    val session = ObserverSession(context)
    val lifecycle = CallLifecycle(simulator)

    override fun before() {
        simulator.resetToIdle()
    }

    override fun after() {
        session.stop()
        simulator.resetToIdle()
    }
}
