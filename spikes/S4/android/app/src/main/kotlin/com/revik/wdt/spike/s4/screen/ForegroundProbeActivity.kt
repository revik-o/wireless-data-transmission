package com.revik.wdt.spike.s4.screen

import android.app.Activity
import android.os.Bundle
import com.revik.wdt.spike.s4.service.CallObserverService

class ForegroundProbeActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (intent.getBooleanExtra(START_OBSERVER_EXTRA, false)) {
            CallObserverService.start(this)
        }
    }

    companion object {
        const val START_OBSERVER_EXTRA = "startObserver"
    }
}
