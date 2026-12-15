package com.revik.wdt.spike.s2.support

import android.os.Bundle
import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry

object MeasurementReport {
    private const val LOG_TAG = "S2"

    fun record(key: String, value: String) {
        Log.i(LOG_TAG, "$key=$value")
        val status = Bundle()
        status.putString(key, value)
        InstrumentationRegistry.getInstrumentation().sendStatus(0, status)
    }
}
